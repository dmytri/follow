"""
CLI interface for the Mastodon Follow Manager.
"""
import click
import os
import json
import webbrowser
import requests
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
import time
from .mastodon_client import MastodonClient
from .storage import Storage
from .engagement_follow_logic import EngagementFollowLogic
from .cleanup_logic import CleanupLogic


def get_credentials_interactive():
    """Get credentials interactively from the user."""
    instance_url = click.prompt('Enter your Mastodon instance URL (e.g., https://mastodon.social)', type=str)
    access_token = click.prompt('Enter your Mastodon access token', type=str, hide_input=True)

    return instance_url, access_token


def get_stored_credentials():
    """Get stored credentials from config file."""
    config_path = Path.home() / '.mastodon_follow_manager' / 'config.json'

    if config_path.exists():
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                return config.get('instance_url'), config.get('access_token')
        except (json.JSONDecodeError, KeyError):
            return None, None
    return None, None


def store_credentials(instance_url, access_token):
    """Store credentials to config file."""
    config_dir = Path.home() / '.mastodon_follow_manager'
    config_dir.mkdir(exist_ok=True)

    config_path = config_dir / 'config.json'
    config = {
        'instance_url': instance_url,
        'access_token': access_token
    }

    with open(config_path, 'w') as f:
        json.dump(config, f)


def clear_stored_credentials():
    """Clear stored credentials."""
    config_path = Path.home() / '.mastodon_follow_manager' / 'config.json'

    if config_path.exists():
        config_path.unlink()


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP request handler for OAuth callback."""

    # Class variables to store the results
    auth_code = None
    state = None
    received_callback = False

    def do_GET(self):
        """Handle GET requests for OAuth callback."""
        # Parse the query parameters
        parsed_path = urlparse(self.path)
        query_params = parse_qs(parsed_path.query)

        # Extract authorization code and state
        code = query_params.get('code', [None])[0]
        state = query_params.get('state', [None])[0]

        # Store the results in class variables
        OAuthCallbackHandler.auth_code = code
        OAuthCallbackHandler.state = state
        OAuthCallbackHandler.received_callback = True

        # Respond to the browser
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()

        if code:
            response_html = """
            <html>
                <head><title>Authentication Successful</title></head>
                <body>
                    <h1>Authentication Successful!</h1>
                    <p>You can now close this window and return to the application.</p>
                </body>
            </html>
            """
        else:
            response_html = """
            <html>
                <head><title>Authentication Failed</title></head>
                <body>
                    <h1>Authentication Failed</h1>
                    <p>No authorization code received. Please try again.</p>
                </body>
            </html>
            """

        self.wfile.write(response_html.encode('utf-8'))

        # Stop the server after receiving the callback
        # This is done in a separate thread to avoid blocking the response
        def stop_server():
            time.sleep(0.1)  # Give the response time to be sent
            self.server.shutdown()

        threading.Thread(target=stop_server).start()


def perform_oauth_login(instance_url):
    """Perform OAuth login flow."""
    # Register the app dynamically
    client_name = "Mastodon Follow Manager"
    redirect_uris = "http://localhost:8080/callback"
    scopes = "read write"

    # Register the application
    register_url = f"{instance_url.rstrip('/')}/api/v1/apps"
    register_data = {
        'client_name': client_name,
        'redirect_uris': redirect_uris,
        'scopes': scopes,
        'website': 'https://github.com/your-username/mastodon-follow-manager'
    }

    try:
        response = requests.post(register_url, data=register_data)
        response.raise_for_status()
        app_data = response.json()

        client_id = app_data['client_id']
        client_secret = app_data['client_secret']

        # Generate a random state parameter
        import secrets
        state = secrets.token_urlsafe(32)

        # Build the authorization URL
        auth_url = (
            f"{instance_url.rstrip('/')}/oauth/authorize?"
            f"client_id={client_id}&"
            f"redirect_uri={redirect_uris}&"
            f"response_type=code&"
            f"scope={scopes.replace(' ', '+')}&"
            f"state={state}"
        )

        click.echo(f"Opening browser to authenticate with {instance_url}...")
        click.echo("Please complete the authorization process in your browser.")
        webbrowser.open(auth_url)

        # Reset class variables
        OAuthCallbackHandler.auth_code = None
        OAuthCallbackHandler.state = None
        OAuthCallbackHandler.received_callback = False

        # Start a local server to receive the callback
        server = HTTPServer(('localhost', 8080), OAuthCallbackHandler)

        # Start the server in a separate thread
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.daemon = True
        server_thread.start()

        click.echo("Waiting for authorization callback...")

        # Wait for the server to process the callback
        timeout = 60  # 60 second timeout
        start_time = time.time()
        while server_thread.is_alive() and OAuthCallbackHandler.auth_code is None and (time.time() - start_time) < timeout:
            time.sleep(0.1)

        auth_code = OAuthCallbackHandler.auth_code
        received_state = OAuthCallbackHandler.state

        if not auth_code:
            raise Exception("Failed to get authorization code or timeout occurred")

        if received_state != state:
            raise Exception("State mismatch - possible CSRF attack")

        # Exchange the authorization code for an access token
        token_url = f"{instance_url.rstrip('/')}/oauth/token"
        token_data = {
            'client_id': client_id,
            'client_secret': client_secret,
            'code': auth_code,
            'grant_type': 'authorization_code',
            'redirect_uri': redirect_uris,
        }

        token_response = requests.post(token_url, data=token_data)
        token_response.raise_for_status()
        token_data = token_response.json()

        access_token = token_data['access_token']

        return instance_url, access_token

    except requests.RequestException as e:
        raise Exception(f"OAuth registration request failed: {e}")
    except Exception as e:
        raise Exception(f"OAuth login failed: {e}")


@click.group()
@click.pass_context
def cli(ctx):
    """Mastodon Follow Manager - A tool to manage your follows."""
    pass


@cli.command()
def login():
    """Log in to your Mastodon account."""
    click.echo("Choose authentication method:")
    click.echo("1. Manual token entry")
    click.echo("2. OAuth (web browser flow)")

    choice = click.prompt("Enter choice (1 or 2)", type=int, default=2)

    if choice == 1:
        instance_url, access_token = get_credentials_interactive()
    elif choice == 2:
        instance_url = click.prompt('Enter your Mastodon instance URL (e.g., https://mastodon.social)', type=str)
        instance_url = instance_url.strip().rstrip('/')  # Normalize the URL

        if not instance_url.startswith(('http://', 'https://')):
            instance_url = 'https://' + instance_url

        instance_url, access_token = perform_oauth_login(instance_url)
    else:
        click.echo("Invalid choice. Please select 1 or 2.")
        return

    # Test the connection
    try:
        client = MastodonClient(instance_url=instance_url, access_token=access_token)
        # Try to get user info to verify credentials
        user = client.get_authenticated_user()
        click.echo(f"Successfully logged in as @{user['username']}!")

        # Store credentials
        store_credentials(instance_url, access_token)
        click.echo("Credentials stored securely.")
    except Exception as e:
        click.echo(f"Failed to log in: {e}", err=True)
        raise click.Abort()


@cli.command()
def logout():
    """Log out and clear stored credentials."""
    clear_stored_credentials()
    click.echo("Successfully logged out.")


def get_client_and_storage():
    """Get Mastodon client and storage, using stored credentials if available."""
    # Try to get credentials from stored config
    instance_url, access_token = get_stored_credentials()

    if not instance_url or not access_token:
        # Check environment variables as fallback
        instance_url = os.environ.get('MASTODON_INSTANCE_URL')
        access_token = os.environ.get('MASTODON_ACCESS_TOKEN')

    if not instance_url or not access_token:
        click.echo("No credentials found. Please run 'follow-manager login' first.", err=True)
        raise click.Abort()

    client = MastodonClient(instance_url=instance_url, access_token=access_token)
    storage = Storage()

    return client, storage


@cli.command()
@click.option('--dry-run', is_flag=True, help='Show what would be followed without actually following')
@click.option('--force', is_flag=True, help='Skip confirmation prompts and proceed automatically')
def engage(dry_run, force):
    """Find and follow users who have engaged with your posts."""
    client, storage = get_client_and_storage()

    if dry_run:
        click.echo("DRY RUN MODE: Showing what would be followed without actually following...")

    # Initialize engagement follow logic
    engagement_logic = EngagementFollowLogic(client, storage)

    click.echo("Finding users who have engaged with your posts...")
    try:
        # Determine if we should confirm based on dry-run and force flags
        confirm = not dry_run and not force
        results = engagement_logic.follow_engagers(confirm=confirm)

        click.echo(f"Found {len(results['followed'])} users to follow")
        click.echo(f"Sent {len(results['requested_approval'])} follow requests requiring approval")
        click.echo(f"Skipped {len(results['skipped'])} users")

        if results['followed']:
            click.echo("\nUsers followed:")
            for user in results['followed']:
                click.echo(f"  - {user['username']} (@{user['acct']})")

        if results['requested_approval']:
            click.echo("\nFollow requests sent (awaiting approval):")
            for user in results['requested_approval']:
                click.echo(f"  - {user['username']} (@{user['acct']})")

        if dry_run:
            click.echo("\nDRY RUN COMPLETE: No actual follows were made.")
        else:
            click.echo("\nEngagement follow process completed!")

    except Exception as e:
        click.echo(f"Error during engagement follow: {e}", err=True)


@cli.command()
@click.option('--dry-run', is_flag=True, help='Show what would be unfollowed without actually unfollowing')
@click.option('--force', is_flag=True, help='Skip confirmation prompts and proceed automatically')
def cleanup(dry_run, force):
    """Clean up who you follow based on specified criteria."""
    client, storage = get_client_and_storage()

    if dry_run:
        click.echo("DRY RUN MODE: Showing what would be unfollowed without actually unfollowing...")

    # Initialize cleanup logic
    cleanup_logic = CleanupLogic(client, storage)

    click.echo("Analyzing accounts you're following...")
    try:
        # Determine if we should confirm based on dry-run and force flags
        confirm = not dry_run and not force
        results = cleanup_logic.cleanup_following(confirm=confirm)

        click.echo(f"Unfollowed {len(results['unfollowed'])} users")
        click.echo(f"Kept following {len(results['kept_following'])} users")

        if results['unfollowed']:
            click.echo("\nUsers unfollowed:")
            for item in results['unfollowed']:
                user = item['user']
                reason = item['reason']
                click.echo(f"  - {user['username']} (@{user['acct']}) - {reason}")

        if results['kept_following']:
            click.echo("\nUsers kept following:")
            for item in results['kept_following']:
                user = item['user']
                reason = item['reason']
                click.echo(f"  - {user['username']} (@{user['acct']}) - {reason}")

        if dry_run:
            click.echo("\nDRY RUN COMPLETE: No actual unfollows were made.")
        else:
            click.echo("\nCleanup process completed!")

    except Exception as e:
        click.echo(f"Error during cleanup: {e}", err=True)


@cli.command()
def status():
    """Show current status and statistics."""
    client, storage = get_client_and_storage()

    try:
        # Get current user info
        current_user = client.get_authenticated_user()
        following_count = current_user['following_count']
        followers_count = current_user['followers_count']

        # Get pending follow requests
        pending_requests = storage.get_pending_follow_requests()

        click.echo(f"Current user: {current_user['username']} (@{current_user['acct']})")
        click.echo(f"Following: {following_count} accounts")
        click.echo(f"Followers: {followers_count} accounts")
        click.echo(f"Pending follow requests: {len(pending_requests)}")

        if pending_requests:
            click.echo("\nPending follow requests:")
            for req in pending_requests:
                click.echo(f"  - {req['username']} (requested at {req['requested_at']})")

    except Exception as e:
        click.echo(f"Error getting status: {e}", err=True)


def main():
    """Main entry point."""
    cli()
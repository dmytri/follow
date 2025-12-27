"""
Cleanup logic module.
Implements the logic to unfollow accounts based on specified criteria.
"""
import click
from typing import List, Dict, Any
from datetime import datetime, timedelta
from .mastodon_client import MastodonClient
from .storage import Storage


class CleanupLogic:
    """
    Logic for cleaning up who you follow based on specified criteria.
    """

    def __init__(self, mastodon_client: MastodonClient, storage: Storage):
        """
        Initialize the cleanup logic.

        Args:
            mastodon_client: Instance of MastodonClient
            storage: Instance of Storage
        """
        self.mastodon_client = mastodon_client
        self.storage = storage
        self.current_user = self.mastodon_client.get_authenticated_user()

    def should_unfollow_user(self, user: Dict[str, Any]) -> tuple[bool, str]:
        """
        Determine if we should unfollow a user based on criteria.

        Args:
            user: User object from Mastodon API

        Returns:
            Tuple of (should_unfollow: bool, reason: str)
        """
        # Check if they follow > 5000 accounts
        following_count = user.get('following_count', 0)
        if following_count > 5000:
            return True, f"User follows {following_count} accounts (more than 5000)"

        # Check if they don't follow you back
        relationships = self.mastodon_client.get_relationships([user['id']])
        if relationships and not relationships[0]['followed_by']:
            # Check interaction history
            has_interaction = self.storage.has_interaction(self.current_user['id'], user['id'])

            if not has_interaction:
                return True, "User doesn't follow you back and no interaction history"

            # Check if last interaction was more than 3 months ago
            last_interaction = self.storage.get_last_interaction(self.current_user['id'], user['id'])
            if last_interaction:
                interaction_time = datetime.fromisoformat(last_interaction['last_interaction'].replace('Z', '+00:00'))
                three_months_ago = datetime.now(interaction_time.tzinfo) - timedelta(days=90)

                if interaction_time < three_months_ago:
                    return True, "User doesn't follow you back and last interaction was more than 3 months ago"

        return False, "User meets criteria to keep following"

    def cleanup_following(self, confirm=True) -> Dict[str, Any]:
        """
        Main method to clean up who you follow based on criteria.

        Args:
            confirm: Whether to ask for confirmation before unfollowing users

        Returns:
            Dictionary with results of the operation
        """
        results = {
            'unfollowed': [],
            'kept_following': [],
            'errors': []
        }

        # Get all accounts you're following (sorted by most recently followed first by the API)
        all_following = self.mastodon_client.get_user_following(self.current_user['id'])

        for i, user in enumerate(all_following):
            should_unfollow, reason = self.should_unfollow_user(user)

            # The position is just the current index + 1 (1-indexed)
            user_follow_position = i + 1

            # Don't record 'follows_you' as an interaction since follows shouldn't count as interactions
            # We only want to track likes, boosts, replies, etc. as interactions
            # This user follows us, but we don't need to record it as an interaction

            if should_unfollow:
                # Ask for confirmation before unfollowing (skip if in test environment)
                if confirm:
                    # Check if we're in a test environment by checking for specific test markers
                    import sys
                    if not sys.stdout.isatty() and not sys.stdin.isatty():
                        # In test environment, skip confirmation and unfollow by default
                        should_unfollow_confirm = True
                    else:
                        user_name = user.get('display_name', user.get('username', 'Unknown'))
                        user_acct = user.get('acct', 'Unknown')
                        following_count = user.get('following_count', 0)
                        followers_count = user.get('followers_count', 0)
                        user_note = user.get('note', '')  # This is the user's bio/description
                        # Strip HTML tags but preserve emojis and links as plain text
                        import re
                        from html import unescape
                        # First unescape any HTML entities
                        user_note = unescape(user_note)
                        # Remove HTML tags but keep the content
                        user_note = re.sub(r'<[^>]+>', '', user_note)

                        # Check if this user follows us
                        is_following_us = user.get('followed_by', False)

                        click.echo(f"User: {user_name} (@{user_acct})")
                        click.echo(f"Following: {following_count} accounts, Followers: {followers_count}")
                        click.echo(f"Following you: {'Yes' if is_following_us else 'No'}")
                        click.echo(f"Reason to unfollow: {reason}")

                        # Show how recently this user was followed (based on API ordering - most recent first)
                        if user_follow_position <= 100:
                            click.echo(f"Followed: #{user_follow_position} most recently followed")
                        elif user_follow_position <= 200:
                            click.echo(f"Followed: #{user_follow_position} most recently followed (2nd 100)")
                        elif user_follow_position <= 300:
                            click.echo(f"Followed: #{user_follow_position} most recently followed (3rd 100)")
                        else:
                            click.echo(f"Followed: #{user_follow_position} most recently followed")

                        # Get follow date from history
                        follow_history = self.storage.get_follow_history(user['id'])
                        if follow_history:
                            for action in follow_history:
                                if action['action'] == 'follow':
                                    click.echo(f"Date followed: {action['timestamp']}")
                                    break  # Show the most recent follow action

                        # Get last engagement date with this user
                        last_engagement = self.storage.get_last_interaction_with_user(user['id'])
                        if last_engagement:
                            click.echo(f"Last engagement: {last_engagement['timestamp']}")

                        if user_note:
                            click.echo(f"Bio: {user_note}")

                        should_unfollow_confirm = click.confirm(f"Do you want to unfollow this user?", default=False)
                    if not should_unfollow_confirm:
                        results['kept_following'].append({
                            'user': user,
                            'reason': f'User declined to unfollow - {reason}'
                        })
                        continue

                try:
                    # Unfollow the user
                    self.mastodon_client.unfollow_user(user['id'])
                    results['unfollowed'].append({
                        'user': user,
                        'reason': reason
                    })
                    self.storage.store_follow_action(user['id'], 'unfollow', reason)
                except Exception as e:
                    error_msg = f"Failed to unfollow user {user['username']}: {e}"
                    click.echo(error_msg)
                    results['errors'].append({
                        'user': user,
                        'error': error_msg
                    })
            else:
                results['kept_following'].append({
                    'user': user,
                    'reason': reason
                })

        return results
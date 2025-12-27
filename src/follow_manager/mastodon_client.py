"""
Mastodon API client module for the Follow Manager.
Handles authentication, API calls, and rate limit management.
"""
import os
import time
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from dotenv import load_dotenv
from mastodon import Mastodon, MastodonAPIError, MastodonRatelimitError

# Load environment variables
load_dotenv()


class MastodonClient:
    """
    A client for interacting with the Mastodon API.
    Handles authentication and rate limiting.
    """
    
    def __init__(self, instance_url: Optional[str] = None, access_token: Optional[str] = None):
        """
        Initialize the Mastodon client.
        
        Args:
            instance_url: The URL of the Mastodon instance (e.g., 'https://mastodon.social')
            access_token: The access token for the Mastodon account
        """
        # Get credentials from parameters or environment
        self.instance_url = instance_url or os.getenv('MASTODON_INSTANCE_URL')
        self.access_token = access_token or os.getenv('MASTODON_ACCESS_TOKEN')
        
        if not self.instance_url or not self.access_token:
            raise ValueError(
                "Mastodon instance URL and access token are required. "
                "Provide them as parameters or set MASTODON_INSTANCE_URL "
                "and MASTODON_ACCESS_TOKEN environment variables."
            )
        
        # Initialize the Mastodon API client
        self.mastodon = Mastodon(
            access_token=self.access_token,
            api_base_url=self.instance_url
        )
        
        # Rate limiting tracking
        self.rate_limit_reset_time = datetime.min
        self.rate_limit_remaining = float('inf')
    
    def _check_rate_limit(self) -> None:
        """Check and handle rate limiting before making API calls."""
        now = datetime.now()
        
        # If we're past the reset time, reset the counter
        if now >= self.rate_limit_reset_time:
            self.rate_limit_remaining = float('inf')
        
        # If we've hit the rate limit, wait until reset
        if self.rate_limit_remaining <= 0:
            wait_time = (self.rate_limit_reset_time - now).total_seconds()
            if wait_time > 0:
                print(f"Rate limit reached. Waiting {wait_time:.2f} seconds...")
                time.sleep(wait_time)
    
    def _update_rate_limit(self, response_headers: Dict[str, Any]) -> None:
        """Update rate limit information from API response headers."""
        try:
            remaining_str = response_headers.get('X-RateLimit-Remaining', 'inf')
            if remaining_str == 'inf' or remaining_str == float('inf'):
                self.rate_limit_remaining = float('inf')
            else:
                self.rate_limit_remaining = int(remaining_str)
            reset_timestamp = int(response_headers.get('X-RateLimit-Reset', 0))
            self.rate_limit_reset_time = datetime.fromtimestamp(reset_timestamp) if reset_timestamp > 0 else datetime.min
        except (ValueError, TypeError, OverflowError):
            # If we can't parse the headers, use defaults
            pass
    
    def get_authenticated_user(self):
        """Get the authenticated user's information."""
        self._check_rate_limit()
        try:
            user = self.mastodon.account_verify_credentials()
            # Only try to update rate limit if the user object has pagination info (not all objects do)
            headers = {}
            if hasattr(user, '_pagination_next') and user._pagination_next:
                headers = user._pagination_next.get('headers', {})
            self._update_rate_limit(headers)
            return user
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)  # Wait 1 minute before retrying
            return self.mastodon.account_verify_credentials()
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def get_user_followers(self, user_id: str) -> List[Dict[str, Any]]:
        """Get followers of a specific user."""
        self._check_rate_limit()
        try:
            followers = self.mastodon.account_followers(user_id)
            # Only try to update rate limit if the last follower object has pagination info
            headers = {}
            if followers and hasattr(followers[-1], '_pagination_next') and followers[-1]._pagination_next:
                headers = followers[-1]._pagination_next.get('headers', {})
            self._update_rate_limit(headers)
            return followers
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            return self.mastodon.account_followers(user_id)
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def get_user_following(self, user_id: str) -> List[Dict[str, Any]]:
        """Get accounts that a specific user is following."""
        self._check_rate_limit()
        try:
            following = self.mastodon.account_following(user_id)
            # Only try to update rate limit if the last following object has pagination info
            headers = {}
            if following and hasattr(following[-1], '_pagination_next') and following[-1]._pagination_next:
                headers = following[-1]._pagination_next.get('headers', {})
            self._update_rate_limit(headers)
            return following
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            return self.mastodon.account_following(user_id)
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def get_user_posts(self, user_id: str) -> List[Dict[str, Any]]:
        """Get posts from a specific user."""
        self._check_rate_limit()
        try:
            posts = self.mastodon.account_statuses(user_id)
            # Only try to update rate limit if the last post object has pagination info
            headers = {}
            if posts and hasattr(posts[-1], '_pagination_next') and posts[-1]._pagination_next:
                headers = posts[-1]._pagination_next.get('headers', {})
            self._update_rate_limit(headers)
            return posts
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            return self.mastodon.account_statuses(user_id)
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def get_post_interactions(self, post_id: str) -> Dict[str, Any]:
        """Get interactions (likes, boosts, replies) for a specific post."""
        self._check_rate_limit()
        try:
            # Get reblogs (boosts), favourites (likes), and replies separately
            reblogs = self.mastodon.status_reblogged_by(post_id)
            favourites = self.mastodon.status_favourited_by(post_id)
            # Get replies by fetching the status context and looking at the replies
            context = self.mastodon.status_context(post_id)
            replies = context['descendants']  # Replies to the post

            # Only try to update rate limit if the last reblog object has pagination info
            headers = {}
            if reblogs and hasattr(reblogs[-1], '_pagination_next') and reblogs[-1]._pagination_next:
                headers = reblogs[-1]._pagination_next.get('headers', {})
            self._update_rate_limit(headers)
            return {
                'reblogs': reblogs,
                'favourites': favourites,
                'replies': replies
            }
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            reblogs = self.mastodon.status_reblogged_by(post_id)
            favourites = self.mastodon.status_favourited_by(post_id)
            context = self.mastodon.status_context(post_id)
            replies = context['descendants']
            # Update rate limit for the retry as well
            headers = {}
            if reblogs and hasattr(reblogs[-1], '_pagination_next') and reblogs[-1]._pagination_next:
                headers = reblogs[-1]._pagination_next.get('headers', {})
            self._update_rate_limit(headers)
            return {
                'reblogs': reblogs,
                'favourites': favourites,
                'replies': replies
            }
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def follow_user(self, user_id: str, reblogs: bool = True) -> Dict[str, Any]:
        """Follow a user. Returns the follow relationship status."""
        self._check_rate_limit()
        try:
            relationship = self.mastodon.account_follow(user_id, reblogs=reblogs)
            self._update_rate_limit({})
            return relationship
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            return self.mastodon.account_follow(user_id, reblogs=reblogs)
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def unfollow_user(self, user_id: str) -> Dict[str, Any]:
        """Unfollow a user. Returns the follow relationship status."""
        self._check_rate_limit()
        try:
            relationship = self.mastodon.account_unfollow(user_id)
            self._update_rate_limit({})
            return relationship
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            return self.mastodon.account_unfollow(user_id)
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
    
    def get_relationships(self, user_ids: List[str]) -> List[Dict[str, Any]]:
        """Get relationships with multiple users."""
        self._check_rate_limit()
        try:
            relationships = self.mastodon.account_relationships(user_ids)
            self._update_rate_limit({})
            return relationships
        except MastodonRatelimitError:
            print("Rate limit exceeded. Waiting before retrying...")
            time.sleep(60)
            return self.mastodon.account_relationships(user_ids)
        except MastodonAPIError as e:
            print(f"API Error: {e}")
            raise
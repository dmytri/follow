"""
Unit tests for the Mastodon client module.
"""
import pytest
from unittest.mock import Mock, patch
from src.follow_manager.mastodon_client import MastodonClient


class TestMastodonClient:
    """Test cases for the MastodonClient class."""
    
    @patch('src.follow_manager.mastodon_client.Mastodon')
    @patch('src.follow_manager.mastodon_client.os.getenv')
    def test_initialization_with_env_vars(self, mock_getenv, mock_mastodon_class):
        """Test initializing MastodonClient with environment variables."""
        # Mock environment variables
        mock_getenv.side_effect = lambda x: 'https://example.com' if x == 'MASTODON_INSTANCE_URL' else 'fake_token'
        
        # Mock the Mastodon instance
        mock_mastodon_instance = Mock()
        mock_mastodon_class.return_value = mock_mastodon_instance
        
        # Create client
        client = MastodonClient()
        
        # Verify it was initialized with env vars
        assert client.instance_url == 'https://example.com'
        assert client.access_token == 'fake_token'
        mock_mastodon_class.assert_called_once_with(
            access_token='fake_token',
            api_base_url='https://example.com'
        )
    
    @patch('src.follow_manager.mastodon_client.Mastodon')
    def test_initialization_with_parameters(self, mock_mastodon_class):
        """Test initializing MastodonClient with explicit parameters."""
        # Mock the Mastodon instance
        mock_mastodon_instance = Mock()
        mock_mastodon_class.return_value = mock_mastodon_instance
        
        # Create client with parameters
        client = MastodonClient(
            instance_url='https://test.com',
            access_token='test_token'
        )
        
        # Verify it was initialized with parameters
        assert client.instance_url == 'https://test.com'
        assert client.access_token == 'test_token'
        mock_mastodon_class.assert_called_once_with(
            access_token='test_token',
            api_base_url='https://test.com'
        )
    
    @patch('src.follow_manager.mastodon_client.os.getenv')
    def test_initialization_missing_credentials(self, mock_getenv):
        """Test that initialization fails when credentials are missing."""
        # Mock environment variables to return None
        mock_getenv.return_value = None
        
        # Verify ValueError is raised
        with pytest.raises(ValueError):
            MastodonClient()
    
    @patch('src.follow_manager.mastodon_client.Mastodon')
    @patch('src.follow_manager.mastodon_client.os.getenv')
    def test_get_authenticated_user(self, mock_getenv, mock_mastodon_class):
        """Test getting authenticated user."""
        # Mock environment variables
        mock_getenv.side_effect = lambda x: 'https://example.com' if x == 'MASTODON_INSTANCE_URL' else 'fake_token'
        
        # Mock the Mastodon instance and its methods
        mock_mastodon_instance = Mock()
        mock_mastodon_class.return_value = mock_mastodon_instance
        
        # Mock user data
        mock_user = Mock()
        mock_user._pagination_next = {}
        mock_mastodon_instance.account_verify_credentials.return_value = mock_user
        
        # Create client and call method
        client = MastodonClient()
        result = client.get_authenticated_user()
        
        # Verify the method was called
        mock_mastodon_instance.account_verify_credentials.assert_called_once()
        assert result == mock_user
    
    @patch('src.follow_manager.mastodon_client.Mastodon')
    @patch('src.follow_manager.mastodon_client.os.getenv')
    def test_follow_user(self, mock_getenv, mock_mastodon_class):
        """Test following a user."""
        # Mock environment variables
        mock_getenv.side_effect = lambda x: 'https://example.com' if x == 'MASTODON_INSTANCE_URL' else 'fake_token'
        
        # Mock the Mastodon instance and its methods
        mock_mastodon_instance = Mock()
        mock_mastodon_class.return_value = mock_mastodon_instance
        
        # Mock relationship data
        mock_relationship = {'following': True, 'requested': False}
        mock_mastodon_instance.account_follow.return_value = mock_relationship
        
        # Create client and call method
        client = MastodonClient()
        result = client.follow_user('user123')
        
        # Verify the method was called correctly
        mock_mastodon_instance.account_follow.assert_called_once_with('user123', reblogs=True)
        assert result == mock_relationship
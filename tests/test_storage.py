"""
Unit tests for the storage module.
"""
import pytest
import tempfile
import os
from datetime import datetime
from src.follow_manager.storage import Storage


class TestStorage:
    """Test cases for the Storage class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        # Create a temporary database file for testing
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.storage = Storage(db_path=self.temp_db.name)
    
    def teardown_method(self):
        """Tear down test fixtures after each test method."""
        os.unlink(self.temp_db.name)
    
    def test_store_and_get_follow_request(self):
        """Test storing and retrieving follow requests."""
        user_id = "123456"
        username = "test_user"
        
        # Store a follow request
        self.storage.store_follow_request(user_id, username)
        
        # Check that the request status is pending
        status = self.storage.get_follow_request_status(user_id)
        assert status == "pending"
        
        # Update the status
        self.storage.update_follow_request_status(user_id, "approved")
        
        # Check that the status was updated
        status = self.storage.get_follow_request_status(user_id)
        assert status == "approved"
    
    def test_get_pending_follow_requests(self):
        """Test getting pending follow requests."""
        # Add a few follow requests
        self.storage.store_follow_request("user1", "username1")
        self.storage.store_follow_request("user2", "username2")
        
        # Update one to approved
        self.storage.update_follow_request_status("user1", "approved")
        
        # Get pending requests
        pending = self.storage.get_pending_follow_requests()
        
        # Should only have one pending request
        assert len(pending) == 1
        assert pending[0]['user_id'] == "user2"
        assert pending[0]['username'] == "username2"
    
    def test_record_and_get_interaction(self):
        """Test recording and retrieving interactions."""
        user1_id = "user1"
        user2_id = "user2"
        
        # Record an interaction
        self.storage.record_interaction(user1_id, user2_id, "like")
        
        # Get the interaction
        interaction = self.storage.get_last_interaction(user1_id, user2_id)
        
        assert interaction is not None
        assert interaction["interaction_type"] == "like"
    
    def test_has_interaction(self):
        """Test checking if an interaction exists."""
        user1_id = "user1"
        user2_id = "user2"
        
        # Initially, no interaction should exist
        assert not self.storage.has_interaction(user1_id, user2_id)
        
        # Record an interaction
        self.storage.record_interaction(user1_id, user2_id, "boost")
        
        # Now, interaction should exist
        assert self.storage.has_interaction(user1_id, user2_id)
    
    def test_store_and_get_follow_history(self):
        """Test storing and retrieving follow history."""
        user_id = "user123"

        # Store a follow action
        self.storage.store_follow_action(user_id, "follow", "Engagement follow")

        # Store an unfollow action
        self.storage.store_follow_action(user_id, "unfollow", "Cleanup: follows too many accounts")

        # Get the follow history
        history = self.storage.get_follow_history(user_id)

        assert len(history) == 2

        # Check that both actions are present (order may vary due to same timestamp)
        actions = [item["action"] for item in history]
        reasons = [item["reason"] for item in history]

        assert "follow" in actions
        assert "unfollow" in actions
        assert "Engagement follow" in reasons
        assert "Cleanup: follows too many accounts" in reasons
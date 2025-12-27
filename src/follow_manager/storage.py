"""
Storage layer for the Follow Manager.
Handles storing follow requests, interaction history, and other data.
Uses SQLite for persistence.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List


class Storage:
    """
    Storage class to handle persistence of follow requests and interaction history.
    Uses SQLite database for storage.
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize the storage layer.
        
        Args:
            db_path: Path to the SQLite database file. Defaults to 'follow_manager.db' in current directory.
        """
        self.db_path = Path(db_path) if db_path else Path("follow_manager.db")
        
        # Ensure the parent directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize the database
        self._init_db()
    
    def _init_db(self) -> None:
        """Initialize the database with required tables."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Table for storing follow requests (pending approval)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS follow_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    username TEXT NOT NULL,
                    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending', -- pending, approved, rejected
                    UNIQUE(user_id)
                )
            """)

            # Table for storing interaction history between users
            # Changed to allow multiple interactions between the same users
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user1_id TEXT NOT NULL,
                    user2_id TEXT NOT NULL,
                    interaction_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    interaction_type TEXT -- like, boost, reply, follow, etc.
                )
            """)

            # Table for storing follow/unfollow actions
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS follow_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    action TEXT NOT NULL, -- follow, unfollow
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    reason TEXT
                )
            """)

            conn.commit()
    
    def store_follow_request(self, user_id: str, username: str) -> None:
        """
        Store a follow request that requires approval.
        
        Args:
            user_id: The ID of the user to follow
            username: The username of the user to follow
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO follow_requests (user_id, username, requested_at, status) VALUES (?, ?, ?, 'pending')",
                (user_id, username, datetime.now().isoformat())
            )
            conn.commit()
    
    def get_follow_request_status(self, user_id: str) -> Optional[str]:
        """
        Get the status of a follow request.
        
        Args:
            user_id: The ID of the user to check
            
        Returns:
            Status of the follow request ('pending', 'approved', 'rejected') or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT status FROM follow_requests WHERE user_id = ?",
                (user_id,)
            )
            result = cursor.fetchone()
            return result[0] if result else None
    
    def update_follow_request_status(self, user_id: str, status: str) -> None:
        """
        Update the status of a follow request.
        
        Args:
            user_id: The ID of the user
            status: New status ('pending', 'approved', 'rejected')
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE follow_requests SET status = ? WHERE user_id = ?",
                (status, user_id)
            )
            conn.commit()
    
    def get_pending_follow_requests(self) -> List[Dict[str, Any]]:
        """
        Get all pending follow requests.
        
        Returns:
            List of pending follow requests
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_id, username, requested_at FROM follow_requests WHERE status = 'pending'"
            )
            rows = cursor.fetchall()
            return [
                {"user_id": row[0], "username": row[1], "requested_at": row[2]}
                for row in rows
            ]
    
    def record_interaction(self, user1_id: str, user2_id: str, interaction_type: str) -> None:
        """
        Record an interaction between two users.

        Args:
            user1_id: ID of the first user
            user2_id: ID of the second user
            interaction_type: Type of interaction ('like', 'boost', 'reply', 'follow', etc.)
        """
        # Ensure consistent ordering for the interaction record
        if user1_id > user2_id:
            user1_id, user2_id = user2_id, user1_id

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO interactions
                (user1_id, user2_id, interaction_timestamp, interaction_type)
                VALUES (?, ?, ?, ?)
            """, (user1_id, user2_id, datetime.now().isoformat(), interaction_type))
            conn.commit()
    
    def get_last_interaction(self, user1_id: str, user2_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the last interaction between two users.

        Args:
            user1_id: ID of the first user
            user2_id: ID of the second user

        Returns:
            Dictionary with interaction details or None if no interaction
        """
        # Ensure consistent ordering for lookup
        if user1_id > user2_id:
            user1_id, user2_id = user2_id, user1_id

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT interaction_timestamp, interaction_type
                FROM interactions
                WHERE user1_id = ? AND user2_id = ?
                ORDER BY interaction_timestamp DESC
                LIMIT 1
            """, (user1_id, user2_id))
            row = cursor.fetchone()
            if row:
                return {
                    "last_interaction": row[0],
                    "interaction_type": row[1]
                }
        return None
    
    def store_follow_action(self, user_id: str, action: str, reason: str = "") -> None:
        """
        Store a follow or unfollow action in history.
        
        Args:
            user_id: ID of the user involved
            action: Action type ('follow' or 'unfollow')
            reason: Reason for the action
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO follow_history (user_id, action, reason)
                VALUES (?, ?, ?)
            """, (user_id, action, reason))
            conn.commit()
    
    def get_follow_history(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get follow history for a specific user.

        Args:
            user_id: ID of the user

        Returns:
            List of follow/unfollow actions for the user
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT action, timestamp, reason
                FROM follow_history
                WHERE user_id = ?
                ORDER BY timestamp DESC
            """, (user_id,))
            rows = cursor.fetchall()
            return [
                {"action": row[0], "timestamp": row[1], "reason": row[2]}
                for row in rows
            ]

    def get_recently_followed_users(self, limit: int = 100) -> List[str]:
        """
        Get the most recently followed users.

        Args:
            limit: Number of recent follows to return (default 100)

        Returns:
            List of user IDs that were most recently followed
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT user_id
                FROM follow_history
                WHERE action = 'follow'
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            return [row[0] for row in rows]
    
    def has_interaction(self, user1_id: str, user2_id: str) -> bool:
        """
        Check if there has been any interaction between two users.

        Args:
            user1_id: ID of the first user
            user2_id: ID of the second user

        Returns:
            True if there has been an interaction, False otherwise
        """
        return self.get_last_interaction(user1_id, user2_id) is not None

    def get_interactions_with_user(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all interactions with a specific user.

        Args:
            user_id: ID of the user

        Returns:
            List of interactions with the user
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            # Get interactions where this user was involved (either as user1 or user2)
            cursor.execute("""
                SELECT user1_id, user2_id, interaction_timestamp, interaction_type
                FROM interactions
                WHERE user1_id = ? OR user2_id = ?
                ORDER BY interaction_timestamp DESC
            """, (user_id, user_id))
            rows = cursor.fetchall()
            interactions = []
            for row in rows:
                # Determine which user is "other" (not the one we're looking for)
                other_user_id = row[1] if row[0] == user_id else row[0]
                interactions.append({
                    "other_user_id": other_user_id,
                    "timestamp": row[2],
                    "interaction_type": row[3]
                })
            return interactions

    def get_last_interaction_with_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the last interaction with a specific user.

        Args:
            user_id: ID of the user

        Returns:
            Dictionary with the last interaction details or None if no interaction
        """
        interactions = self.get_interactions_with_user(user_id)
        return interactions[0] if interactions else None
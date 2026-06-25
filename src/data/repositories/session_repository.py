"""
Session repository for MongoDB CRUD operations.

This module implements the repository pattern for session management,
providing a clean interface for database operations.
"""

from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from src.data.models.session import SessionDocument, SessionState
from src.utils.logging import get_logger

logger = get_logger(__name__)


class SessionRepository:
    """
    Repository for session CRUD operations.
    
    Implements the repository pattern to abstract MongoDB operations
    and provide a clean interface for session management.
    """

    def __init__(self, database: AsyncIOMotorDatabase) -> None:
        """
        Initialize repository with database connection.
        
        Args:
            database: MongoDB database instance
        """
        self.db = database
        self.collection = database.sessions

    async def create(self, session: SessionDocument) -> SessionDocument:
        """
        Create a new session in the database.
        
        Args:
            session: Session document to create
            
        Returns:
            SessionDocument: Created session
            
        Raises:
            Exception: If creation fails
        """
        try:
            logger.debug(f"Creating session: {session.session_id}")
            
            # Convert to MongoDB document format
            doc = session.to_mongo()
            
            # Insert into database
            result = await self.collection.insert_one(doc)
            
            logger.info(f"Session created: {session.session_id}")
            return session
            
        except Exception as e:
            logger.error(f"Failed to create session {session.session_id}: {e}")
            raise

    async def get_by_id(self, session_id: str) -> Optional[SessionDocument]:
        """
        Retrieve a session by ID.
        
        Args:
            session_id: Session identifier
            
        Returns:
            SessionDocument if found, None otherwise
        """
        try:
            logger.debug(f"Retrieving session: {session_id}")
            
            # Query database
            doc = await self.collection.find_one({"session_id": session_id})
            
            if doc is None:
                logger.debug(f"Session not found: {session_id}")
                return None
            
            # Convert from MongoDB document
            session = SessionDocument.from_mongo(doc)
            logger.debug(f"Session retrieved: {session_id}")
            return session
            
        except Exception as e:
            logger.error(f"Failed to retrieve session {session_id}: {e}")
            raise

    async def update(self, session: SessionDocument) -> bool:
        """
        Update an existing session.
        
        Args:
            session: Session document with updated data
            
        Returns:
            bool: True if updated, False if not found
            
        Raises:
            Exception: If update fails
        """
        try:
            logger.debug(f"Updating session: {session.session_id}")
            
            # Convert to MongoDB document format
            doc = session.to_mongo()
            
            # Remove _id if present (can't update _id)
            doc.pop("_id", None)
            
            # Update in database
            result = await self.collection.update_one(
                {"session_id": session.session_id},
                {"$set": doc},
            )
            
            if result.matched_count == 0:
                logger.warning(f"Session not found for update: {session.session_id}")
                return False
            
            logger.info(f"Session updated: {session.session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update session {session.session_id}: {e}")
            raise

    async def delete(self, session_id: str) -> bool:
        """
        Delete a session by ID.
        
        Args:
            session_id: Session identifier
            
        Returns:
            bool: True if deleted, False if not found
            
        Raises:
            Exception: If deletion fails
        """
        try:
            logger.debug(f"Deleting session: {session_id}")
            
            # Delete from database
            result = await self.collection.delete_one({"session_id": session_id})
            
            if result.deleted_count == 0:
                logger.warning(f"Session not found for deletion: {session_id}")
                return False
            
            logger.info(f"Session deleted: {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete session {session_id}: {e}")
            raise

    async def get_active_sessions(self, limit: int = 100) -> list[SessionDocument]:
        """
        Retrieve all active sessions.
        
        Args:
            limit: Maximum number of sessions to return
            
        Returns:
            list[SessionDocument]: List of active sessions
        """
        try:
            logger.debug("Retrieving active sessions")
            
            # Query for active sessions
            cursor = self.collection.find(
                {"state": SessionState.ACTIVE.value}
            ).limit(limit)
            
            # Convert documents to SessionDocument objects
            docs = await cursor.to_list(length=limit)
            sessions = [SessionDocument.from_mongo(doc) for doc in docs]
            
            logger.debug(f"Retrieved {len(sessions)} active sessions")
            return sessions
            
        except Exception as e:
            logger.error(f"Failed to retrieve active sessions: {e}")
            raise

    async def get_by_user_hash(self, user_hash: str, limit: int = 10) -> list[SessionDocument]:
        """
        Retrieve sessions by user hash.
        
        Useful for finding previous sessions from the same user
        for duplicate detection.
        
        Args:
            user_hash: User identity hash
            limit: Maximum number of sessions to return
            
        Returns:
            list[SessionDocument]: List of user's sessions
        """
        try:
            logger.debug(f"Retrieving sessions for user hash: {user_hash[:8]}...")
            
            # Query for user's sessions, sorted by most recent first
            cursor = self.collection.find(
                {"user_hash": user_hash}
            ).sort("created_at", -1).limit(limit)
            
            # Convert documents to SessionDocument objects
            docs = await cursor.to_list(length=limit)
            sessions = [SessionDocument.from_mongo(doc) for doc in docs]
            
            logger.debug(f"Retrieved {len(sessions)} sessions for user")
            return sessions
            
        except Exception as e:
            logger.error(f"Failed to retrieve sessions for user: {e}")
            raise

# Made with Bob

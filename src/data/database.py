"""
MongoDB database connection and management.

This module handles the MongoDB connection lifecycle and provides
access to database collections.
"""

from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from src.core.config import get_settings
from src.core.exceptions import AppException
from src.utils.logging import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """
    Manages MongoDB connection and provides database access.
    
    This class implements a singleton pattern to ensure only one
    database connection is created and reused throughout the application.
    """

    _client: Optional[AsyncIOMotorClient] = None
    _database: Optional[AsyncIOMotorDatabase] = None

    @classmethod
    async def connect(cls) -> None:
        """
        Establish connection to MongoDB.
        
        Creates a connection pool and verifies connectivity.
        Should be called during application startup.
        
        Raises:
            AppException: If connection fails
        """
        if cls._client is not None:
            logger.warning("Database already connected")
            return

        settings = get_settings()
        
        try:
            logger.info(f"Connecting to MongoDB at {settings.mongodb_url}")
            
            # Create client with connection pool
            cls._client = AsyncIOMotorClient(
                settings.mongodb_url,
                serverSelectionTimeoutMS=5000,  # 5 second timeout
                maxPoolSize=10,  # Maximum 10 connections in pool
                minPoolSize=1,   # Keep at least 1 connection open
            )
            
            # Get database
            cls._database = cls._client.get_database(settings.mongodb_db_name)
            
            # Verify connection by pinging
            await cls._client.admin.command("ping")
            
            logger.info(f"Successfully connected to MongoDB database: {settings.mongodb_db_name}")
            
            # Create indexes
            await cls._create_indexes()
            
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise AppException(
                message="Failed to connect to database",
                details={"error": str(e), "url": settings.mongodb_url},
            ) from e

    @classmethod
    async def disconnect(cls) -> None:
        """
        Close MongoDB connection.
        
        Should be called during application shutdown to properly
        close all connections in the pool.
        """
        if cls._client is None:
            logger.warning("Database not connected")
            return

        logger.info("Closing MongoDB connection")
        cls._client.close()
        cls._client = None
        cls._database = None
        logger.info("MongoDB connection closed")

    @classmethod
    def get_database(cls) -> AsyncIOMotorDatabase:
        """
        Get the database instance.
        
        Returns:
            AsyncIOMotorDatabase: MongoDB database instance
            
        Raises:
            AppException: If database is not connected
        """
        if cls._database is None:
            raise AppException(
                message="Database not connected. Call connect() first.",
            )
        return cls._database

    @classmethod
    async def _create_indexes(cls) -> None:
        """
        Create database indexes for optimal query performance.
        
        Indexes are created on:
        - sessions.session_id (unique)
        - sessions.expires_at (TTL index for auto-cleanup)
        - requests.user_hash (for duplicate detection)
        - requests.metadata.created_at (for time-based queries)
        """
        if cls._database is None:
            return

        logger.info("Creating database indexes")
        
        try:
            # Sessions collection indexes
            sessions = cls._database.sessions
            
            # Unique index on session_id
            await sessions.create_index("session_id", unique=True)
            
            # TTL index on expires_at (auto-delete expired sessions)
            await sessions.create_index(
                "expires_at",
                expireAfterSeconds=0,  # Delete immediately when expires_at is reached
            )
            
            # Index on state for filtering
            await sessions.create_index("state")
            
            # Requests collection indexes
            requests = cls._database.requests
            
            # Index on user_hash for duplicate detection
            await requests.create_index("user_hash")
            
            # Index on created_at for time-based queries
            await requests.create_index("metadata.created_at")
            
            # Compound index for user + time queries
            await requests.create_index([
                ("user_hash", 1),
                ("metadata.created_at", -1),
            ])
            
            logger.info("Database indexes created successfully")
            
        except Exception as e:
            logger.error(f"Failed to create indexes: {e}")
            # Don't raise - indexes are optimization, not critical


# Convenience functions for dependency injection
async def get_database() -> AsyncIOMotorDatabase:
    """
    FastAPI dependency for injecting database.
    
    Usage:
        @app.get("/")
        async def root(db: AsyncIOMotorDatabase = Depends(get_database)):
            return await db.sessions.find_one()
    
    Returns:
        AsyncIOMotorDatabase: Database instance
    """
    return DatabaseManager.get_database()

# Made with Bob

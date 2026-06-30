"""Repository for managing Request documents in MongoDB."""

from datetime import datetime
from typing import Any, Optional

from motor.motor_asyncio import AsyncIOMotorCollection

from src.data.models.request import RequestDocument


class RequestRepository:
    """Repository for CRUD operations on Request documents.
    
    This repository provides methods to create, read, update, and delete
    engineering requests stored in MongoDB. It handles the conversion between
    RequestDocument objects and MongoDB documents.
    
    Attributes:
        collection: The MongoDB collection for storing requests.
    """

    def __init__(self, collection: AsyncIOMotorCollection):
        """Initialize the repository with a MongoDB collection.
        
        Args:
            collection: The Motor collection for request documents.
        """
        self.collection = collection

    async def create(self, request: RequestDocument) -> RequestDocument:
        """Create a new request in the database.
        
        Args:
            request: The RequestDocument to create.
            
        Returns:
            The created RequestDocument.
            
        Raises:
            Exception: If the insert operation fails.
        """
        doc = request.to_mongo()
        result = await self.collection.insert_one(doc)
        
        if not result.acknowledged:
            raise Exception("Failed to create request")
            
        return request

    async def get_by_id(self, request_id: str) -> Optional[RequestDocument]:
        """Retrieve a request by its ID.
        
        Args:
            request_id: The unique identifier of the request.
            
        Returns:
            The RequestDocument if found, None otherwise.
        """
        doc = await self.collection.find_one({"request_id": request_id})
        
        if doc is None:
            return None
            
        return RequestDocument.from_mongo(doc)

    async def get_by_user_hash(
        self,
        user_hash: str,
        since: Optional[datetime] = None,
    ) -> list[RequestDocument]:
        """Retrieve all requests for a specific user.
        
        Args:
            user_hash: The privacy-preserving hash of the user's identity.
            since: Optional datetime to filter requests created after this date.
            
        Returns:
            List of RequestDocuments for the user (empty list if none found).
        """
        query = {"user_hash": user_hash}
        
        # Add date filter if provided
        if since is not None:
            query["created_at"] = {"$gte": since}
        
        cursor = self.collection.find(query)
        docs = await cursor.to_list(length=None)
        
        return [RequestDocument.from_mongo(doc) for doc in docs]

    async def update(self, request: RequestDocument) -> bool:
        """Update an existing request.
        
        Args:
            request: The RequestDocument with updated data.
            
        Returns:
            True if the request was updated, False if not found.
        """
        doc = request.to_mongo()
        # Remove _id if present to avoid update errors
        doc.pop("_id", None)
        
        result = await self.collection.update_one(
            {"request_id": request.request_id},
            {"$set": doc}
        )
        
        return result.matched_count > 0

    async def delete(self, request_id: str) -> bool:
        """Delete a request by its ID.
        
        Args:
            request_id: The unique identifier of the request to delete.
            
        Returns:
            True if the request was deleted, False if not found.
        """
        result = await self.collection.delete_one({"request_id": request_id})
        return result.deleted_count > 0

    async def find_by_field(self, field_path: str, value: Any) -> list[RequestDocument]:
        """Find requests by a specific field value.
        
        This method supports dot notation for nested fields, e.g.,
        "request_data.request_type" to query nested data.
        
        Args:
            field_path: The field path (supports dot notation for nested fields).
            value: The value to match.
            
        Returns:
            List of matching RequestDocuments (empty list if none found).
        """
        cursor = self.collection.find({field_path: value})
        docs = await cursor.to_list(length=None)
        
        return [RequestDocument.from_mongo(doc) for doc in docs]

    async def find_by_query(self, query: dict[str, Any]) -> list[RequestDocument]:
        """Find requests matching a custom query.
        
        Args:
            query: MongoDB query dictionary.
            
        Returns:
            List of matching RequestDocuments (empty list if none found).
        """
        cursor = self.collection.find(query)
        docs = await cursor.to_list(length=None)
        
        return [RequestDocument.from_mongo(doc) for doc in docs]

    async def count_by_user_hash(self, user_hash: str) -> int:
        """Count the number of requests for a specific user.
        
        Args:
            user_hash: The privacy-preserving hash of the user's identity.
            
        Returns:
            The number of requests for the user.
        """
        count = await self.collection.count_documents({"user_hash": user_hash})
        return count

    async def exists(self, request_id: str) -> bool:
        """Check if a request exists.
        
        Args:
            request_id: The unique identifier of the request.
            
        Returns:
            True if the request exists, False otherwise.
        """
        count = await self.collection.count_documents(
            {"request_id": request_id},
            limit=1
        )
        return count > 0

# Made with Bob

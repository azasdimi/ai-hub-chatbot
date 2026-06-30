"""
Request data model for MongoDB.

Represents a completed engineering request that has been permanently saved.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RequestStatus(str, Enum):
    """Status of an engineering request."""
    SUBMITTED = "submitted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"


class RequestMetadata(BaseModel):
    """Metadata for request tracking and schema evolution."""

    prompt_version: str = Field(..., description="Version of prompt configuration used")
    schema_version: str = Field(default="1.0", description="Data format version")
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Request creation timestamp",
    )


class RequestDocument(BaseModel):
    """
    MongoDB document model for completed requests.
    
    This model represents permanently stored engineering requests
    that have been successfully collected through conversations.
    """

    request_id: str = Field(..., description="Unique request identifier")
    session_id: str = Field(..., description="Session that created this request")
    user_hash: str = Field(..., description="Privacy-preserving user identifier (SHA-256)")
    
    # Flexible schema for request data
    request_data: dict[str, Any] = Field(
        ...,
        description="Collected request data (flexible schema)",
    )
    
    # Status tracking
    status: RequestStatus = Field(
        default=RequestStatus.SUBMITTED,
        description="Current status of the request",
    )
    
    # Timestamps
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(datetime.UTC if hasattr(datetime, 'UTC') else timezone.utc),
        description="Request creation timestamp",
    )
    
    # Metadata for tracking (optional for backward compatibility)
    metadata: RequestMetadata | None = Field(
        default=None,
        description="Request metadata (optional)",
    )

    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat(),
        }
    )

    def to_mongo(self) -> dict[str, Any]:
        """
        Convert to MongoDB document format.
        
        Returns:
            dict: Document ready for MongoDB insertion
        """
        data = self.model_dump(by_alias=True)
        # Convert metadata to dict
        if isinstance(data["metadata"], RequestMetadata):
            data["metadata"] = data["metadata"].model_dump()
        return data

    @classmethod
    def from_mongo(cls, data: dict[str, Any]) -> "RequestDocument":
        """
        Create instance from MongoDB document.
        
        Args:
            data: MongoDB document
            
        Returns:
            RequestDocument: Parsed request document
        """
        # Convert metadata dict to RequestMetadata object
        if "metadata" in data and isinstance(data["metadata"], dict):
            data["metadata"] = RequestMetadata(**data["metadata"])
        return cls(**data)

    def get_field(self, field_name: str, default: Any = None) -> Any:
        """
        Get a field from request_data with optional default.
        
        Args:
            field_name: Name of the field to retrieve
            default: Default value if field doesn't exist
            
        Returns:
            Field value or default
        """
        return self.request_data.get(field_name, default)

    def has_field(self, field_name: str) -> bool:
        """
        Check if a field exists in request_data.
        
        Args:
            field_name: Name of the field to check
            
        Returns:
            bool: True if field exists, False otherwise
        """
        return field_name in self.request_data

    @property
    def request_type(self) -> str | None:
        """Get request type from request_data."""
        return self.get_field("request_type")

    @property
    def environment(self) -> str | None:
        """Get environment from request_data."""
        return self.get_field("environment")

    @property
    def requester_name(self) -> str | None:
        """Get requester name from request_data."""
        return self.get_field("requester_name")

    @property
    def employee_id(self) -> str | None:
        """Get employee ID from request_data."""
        return self.get_field("employee_id")

    @property
    def justification(self) -> str | None:
        """Get justification from request_data."""
        return self.get_field("justification")

# Made with Bob

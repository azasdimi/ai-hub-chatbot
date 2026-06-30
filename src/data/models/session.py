"""
Session data model for MongoDB.

Represents an active conversation session with state and collected data.
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from src.core.config import get_settings


class SessionState(str, Enum):
    """Session lifecycle states."""

    ACTIVE = "active"
    AWAITING_DUPLICATE_CONFIRMATION = "awaiting_duplicate_confirmation"
    COMPLETED = "completed"
    EXPIRED = "expired"


class Message(BaseModel):
    """Conversation message."""

    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SessionDocument(BaseModel):
    """
    MongoDB document model for sessions.
    
    This model represents the structure of session documents stored
    in the sessions collection.
    """

    session_id: str = Field(..., description="Unique session identifier")
    user_hash: Optional[str] = Field(None, description="Privacy-preserving user identifier")
    state: SessionState = Field(default=SessionState.ACTIVE, description="Current session state")
    
    # Collected data from conversation
    collected_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Data collected during conversation",
    )
    
    # Duplicate detection context (when awaiting confirmation)
    pending_duplicate: Optional[dict[str, Any]] = Field(
        None,
        description="Information about detected duplicate request",
    )
    
    # Conversation history
    conversation_history: list[Message] = Field(
        default_factory=list,
        description="Full conversation history",
    )
    
    # Timestamps
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Session creation timestamp",
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Last update timestamp",
    )
    expires_at: datetime = Field(
        default_factory=lambda: datetime.utcnow() + timedelta(minutes=get_settings().session_ttl_minutes),
        description="Session expiration timestamp (for TTL index)",
    )

    class Config:
        """Pydantic configuration."""

        json_encoders = {
            datetime: lambda v: v.isoformat(),
        }
        use_enum_values = True

    def to_mongo(self) -> dict[str, Any]:
        """
        Convert to MongoDB document format.
        
        Returns:
            dict: Document ready for MongoDB insertion
        """
        data = self.model_dump(by_alias=True)
        # Convert Message objects to dicts
        data["conversation_history"] = [
            msg.model_dump() if isinstance(msg, Message) else msg
            for msg in data["conversation_history"]
        ]
        return data

    @classmethod
    def from_mongo(cls, data: dict[str, Any]) -> "SessionDocument":
        """
        Create instance from MongoDB document.
        
        Args:
            data: MongoDB document
            
        Returns:
            SessionDocument: Parsed session document
        """
        # Convert conversation history dicts to Message objects
        if "conversation_history" in data:
            data["conversation_history"] = [
                Message(**msg) if isinstance(msg, dict) else msg
                for msg in data["conversation_history"]
            ]
        return cls(**data)

    def add_message(self, role: str, content: str) -> None:
        """
        Add a message to conversation history.
        
        Args:
            role: Message role ("user" or "assistant")
            content: Message content
        """
        self.conversation_history.append(
            Message(role=role, content=content)
        )
        self.updated_at = datetime.utcnow()

    def update_collected_data(self, field: str, value: Any) -> None:
        """
        Update a field in collected data.
        
        Args:
            field: Field name
            value: Field value
        """
        self.collected_data[field] = value
        self.updated_at = datetime.utcnow()

    def is_expired(self) -> bool:
        """
        Check if session has expired.
        
        Returns:
            bool: True if expired, False otherwise
        """
        return datetime.utcnow() > self.expires_at

    def mark_completed(self) -> None:
        """Mark session as completed."""
        self.state = SessionState.COMPLETED
        self.updated_at = datetime.utcnow()

    def mark_expired(self) -> None:
        """Mark session as expired."""
        self.state = SessionState.EXPIRED
        self.updated_at = datetime.utcnow()

# Made with Bob

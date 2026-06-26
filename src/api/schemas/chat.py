"""
API request/response schemas for chat endpoints.

These Pydantic models define the structure of API requests and responses
for the chat conversation endpoints.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from src.data.models.session import SessionState


class StartChatRequest(BaseModel):
    """Request to start a new chat session."""

    user_name: Optional[str] = Field(
        None,
        description="Optional user name for personalization",
        max_length=100,
    )
    employee_id: Optional[str] = Field(
        None,
        description="Optional employee ID for duplicate detection",
        max_length=50,
    )


class StartChatResponse(BaseModel):
    """Response after starting a new chat session."""

    session_id: str = Field(..., description="Unique session identifier")
    message: str = Field(..., description="Initial greeting message from the assistant")
    expires_at: datetime = Field(..., description="Session expiration timestamp")


class SendMessageRequest(BaseModel):
    """Request to send a message in an existing session."""

    session_id: str = Field(..., description="Session identifier")
    message: str = Field(
        ...,
        description="User's message",
        min_length=1,
        max_length=2000,
    )


class SendMessageResponse(BaseModel):
    """Response after sending a message."""

    session_id: str = Field(..., description="Session identifier")
    user_message: str = Field(..., description="The user's message that was sent")
    assistant_message: str = Field(..., description="Assistant's response")
    session_state: SessionState = Field(..., description="Current session state")
    collected_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Data collected so far in the conversation",
    )


class GetSessionResponse(BaseModel):
    """Response when retrieving session details."""

    session_id: str = Field(..., description="Session identifier")
    state: SessionState = Field(..., description="Current session state")
    collected_data: dict[str, Any] = Field(..., description="Collected data")
    conversation_history: list[dict[str, Any]] = Field(
        ...,
        description="Full conversation history",
    )
    created_at: datetime = Field(..., description="Session creation timestamp")
    expires_at: datetime = Field(..., description="Session expiration timestamp")
    user_hash: Optional[str] = Field(None, description="User hash if available")


class DeleteSessionResponse(BaseModel):
    """Response after deleting a session."""

    session_id: str = Field(..., description="Deleted session identifier")
    message: str = Field(..., description="Confirmation message")


class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[dict[str, Any]] = Field(None, description="Additional error details")

# Made with Bob

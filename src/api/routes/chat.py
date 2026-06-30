"""
Chat API routes for managing conversation sessions.

This module provides REST endpoints for:
- Starting new chat sessions
- Sending messages to active sessions
- Retrieving session details
- Deleting sessions
"""

from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.schemas.chat import (
    DeleteSessionResponse,
    ErrorResponse,
    GetSessionResponse,
    SendMessageRequest,
    SendMessageResponse,
    StartChatRequest,
    StartChatResponse,
)
from src.core.config import get_settings
from src.core.security import create_user_hash
from src.data.database import DatabaseManager
from src.data.models.session import Message, SessionDocument, SessionState
from src.data.repositories.request_repository import RequestRepository
from src.data.repositories.session_repository import SessionRepository
from src.llm.ollama_client import OllamaClient
from src.services.conversation_service import ConversationService
from src.services.request_persistence_service import RequestPersistenceService
from src.utils.logging import get_logger
from src.utils.validation import validate_message_content, validate_session_id, validate_user_info
from src.core.exceptions import InvalidInputError

logger = get_logger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


def get_session_repository() -> SessionRepository:
    """Dependency to get session repository."""
    db = DatabaseManager.get_database()
    collection = db.get_collection("sessions")
    return SessionRepository(collection)


def get_request_repository() -> RequestRepository:
    """Dependency to get request repository."""
    db = DatabaseManager.get_database()
    collection = db.get_collection("requests")
    return RequestRepository(collection)


def get_conversation_service(
    request_repository: Annotated[RequestRepository, Depends(get_request_repository)],
) -> ConversationService:
    """Dependency to get conversation service."""
    settings = get_settings()
    llm_client = OllamaClient(
        base_url=settings.ollama_url,
        model=settings.ollama_model,
        timeout=settings.ollama_timeout,
    )
    
    # Load prompts config for duplicate detection
    import yaml
    from pathlib import Path
    from src.services.duplicate_detection_service import DuplicateDetectionService
    
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts_config = yaml.safe_load(f)
    
    # Create duplicate detection service
    duplicate_service = DuplicateDetectionService(
        llm_client=llm_client,
        request_repository=request_repository,
        prompts=prompts_config,
    )
    
    return ConversationService(
        llm_client=llm_client,
        duplicate_detection_service=duplicate_service,
    )


def get_request_persistence_service(
    request_repository: Annotated[RequestRepository, Depends(get_request_repository)],
) -> RequestPersistenceService:
    """Dependency to get request persistence service."""
    settings = get_settings()
    # Load prompts config for version tracking
    import yaml
    from pathlib import Path
    
    # Path goes from src/api/routes/chat.py -> src/api/routes -> src/api -> src -> project root -> config/prompts.yaml
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts_config = yaml.safe_load(f)
    
    return RequestPersistenceService(
        request_repository=request_repository,
        prompts_config=prompts_config,
    )


@router.post(
    "/start",
    response_model=StartChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Start a new chat session",
    description="Initialize a new conversation session with optional user information.",
)
async def start_chat(
    request: StartChatRequest,
    repository: Annotated[SessionRepository, Depends(get_session_repository)],
) -> StartChatResponse:
    """
    Start a new chat session.
    
    Creates a new session with a unique ID and returns an initial greeting.
    If user information is provided, it will be used for personalization
    and duplicate detection.
    
    Args:
        request: Optional user information (name, employee_id)
        repository: Session repository dependency
        
    Returns:
        StartChatResponse with session_id, greeting message, and expiration time
    """
    settings = get_settings()
    
    # Validate user information if provided
    try:
        validated_name, validated_employee_id = validate_user_info(
            request.user_name,
            request.employee_id
        )
    except InvalidInputError as e:
        logger.warning(f"Invalid user info in start_chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "InvalidInput",
                "message": str(e),
            },
        )
    
    # Generate session ID
    session_id = uuid4().hex
    
    # Create user hash if both name and employee_id provided
    user_hash = None
    if validated_name and validated_employee_id:
        user_hash = create_user_hash(validated_name, validated_employee_id)
    
    # Create initial greeting message
    if request.user_name:
        greeting = (
            f"Hello {request.user_name}! I'm here to help you submit an engineering request. "
            "I'll guide you through the process by asking a few questions. "
            "Let's start: What type of request would you like to make?"
        )
    else:
        greeting = (
            "Hello! I'm here to help you submit an engineering request. "
            "I'll guide you through the process by asking a few questions. "
            "Let's start: What type of request would you like to make?"
        )
    
    # Calculate expiration time
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.session_ttl_minutes
    )
    
    # Create session document
    session = SessionDocument(
        session_id=session_id,
        user_hash=user_hash,
        state=SessionState.ACTIVE,
        collected_data={},
        conversation_history=[
            Message(
                role="assistant",
                content=greeting,
                timestamp=datetime.now(timezone.utc),
            )
        ],
        created_at=datetime.now(timezone.utc),
        expires_at=expires_at,
    )
    
    # Save to database
    await repository.create(session)
    
    return StartChatResponse(
        session_id=session_id,
        message=greeting,
        expires_at=expires_at,
    )


@router.post(
    "/message",
    response_model=SendMessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a message to a chat session",
    description="Send a user message and receive an assistant response.",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Session not found",
        },
        400: {
            "model": ErrorResponse,
            "description": "Session is expired or completed",
        },
    },
)
async def send_message(
    request: SendMessageRequest,
    repository: Annotated[SessionRepository, Depends(get_session_repository)],
    conversation_service: Annotated[ConversationService, Depends(get_conversation_service)],
    persistence_service: Annotated[RequestPersistenceService, Depends(get_request_persistence_service)],
) -> SendMessageResponse:
    """
    Send a message to an active chat session.
    
    Processes the user's message, generates an assistant response,
    and updates the conversation history and collected data.
    
    Args:
        request: Message request with session_id and message content
        repository: Session repository dependency
        conversation_service: Conversation service dependency
        
    Returns:
        SendMessageResponse with assistant's reply and updated session state
        
    Raises:
        HTTPException: If session not found, expired, or completed
    """
    # Validate inputs
    try:
        validated_session_id = validate_session_id(request.session_id)
        validated_message = validate_message_content(request.message)
    except InvalidInputError as e:
        logger.warning(f"Invalid input in send_message: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "InvalidInput",
                "message": str(e),
            },
        )
    
    # Retrieve session
    session = await repository.get_by_id(validated_session_id)
    
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "SessionNotFound",
                "message": f"Session {request.session_id} not found",
            },
        )
    
    # Check session state
    if session.state == SessionState.EXPIRED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "SessionExpired",
                "message": "This session has expired. Please start a new session.",
            },
        )
    
    if session.state == SessionState.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "SessionCompleted",
                "message": "This session is already completed. Please start a new session.",
            },
        )
    
    # Add user message to history (use validated message)
    user_message = Message(
        role="user",
        content=validated_message,
        timestamp=datetime.now(timezone.utc),
    )
    session.conversation_history.append(user_message)
    
    try:
        # Handle duplicate confirmation state
        if session.state == SessionState.AWAITING_DUPLICATE_CONFIRMATION:
            should_proceed, assistant_response = conversation_service.handle_duplicate_confirmation(
                user_response=validated_message,
            )
            
            if should_proceed:
                # User confirmed - complete the session
                session.state = SessionState.COMPLETED
                session.pending_duplicate = None
            else:
                # Check if response was unclear (ask again)
                if "didn't quite understand" in assistant_response:
                    # Keep in confirmation state
                    pass
                else:
                    # User declined - reset session for new request
                    session.state = SessionState.ACTIVE
                    session.collected_data = {}
                    session.pending_duplicate = None
        else:
            # Normal conversation flow
            assistant_response, updated_data, pending_duplicate = await conversation_service.process_message(
                session=session,
                user_message=validated_message,
            )
            
            # Update collected data
            session.collected_data = updated_data
            
            # Handle duplicate detection result
            if pending_duplicate:
                # Duplicate found - wait for user confirmation
                session.state = SessionState.AWAITING_DUPLICATE_CONFIRMATION
                session.pending_duplicate = pending_duplicate
            elif conversation_service._is_complete(updated_data):
                # No duplicate and all fields collected - complete
                session.state = SessionState.COMPLETED
        
    except Exception as e:
        # Handle errors gracefully - don't expose internal errors to user
        logger.error(
            f"Error processing message for session {session.session_id}: {e}",
            exc_info=True,
            extra={
                "session_id": session.session_id,
                "user_message": request.message[:100],  # Truncate for logging
                "error_type": type(e).__name__,
            }
        )
        assistant_response = (
            "I'm having trouble processing your message right now. "
            "Please try again or rephrase your response."
        )
    
    # Add assistant response to history
    assistant_message = Message(
        role="assistant",
        content=assistant_response,
        timestamp=datetime.now(timezone.utc),
    )
    session.conversation_history.append(assistant_message)
    
    # Update session in database
    await repository.update(session)
    
    # Save request if session is completed
    if session.state == SessionState.COMPLETED:
        try:
            saved_request = await persistence_service.save_completed_request(session)
            logger.info(
                f"Request persisted: {saved_request.request_id} "
                f"(session: {session.session_id})"
            )
        except Exception as e:
            # Log error but don't fail the response
            # The session is already marked as completed
            logger.error(
                f"Failed to persist request for session {session.session_id}: {e}",
                exc_info=True,
            )
    
    return SendMessageResponse(
        session_id=session.session_id,
        user_message=validated_message,
        assistant_message=assistant_response,
        session_state=session.state,
        collected_data=session.collected_data,
    )

# Made with Bob



@router.get(
    "/{session_id}",
    response_model=GetSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get session details",
    description="Retrieve the current state and conversation history of a session.",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Session not found",
        },
    },
)
async def get_session(
    session_id: str,
    repository: Annotated[SessionRepository, Depends(get_session_repository)],
) -> GetSessionResponse:
    """
    Retrieve session details.
    
    Returns the complete session state including conversation history,
    collected data, and metadata.
    
    Args:
        session_id: The unique session identifier
        repository: Session repository dependency
        
    Returns:
        GetSessionResponse with full session details
        
    Raises:
        HTTPException: If session not found
    """
    # Retrieve session
    session = await repository.get_by_id(session_id)
    
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "SessionNotFound",
                "message": f"Session {session_id} not found",
            },
        )
    
    # Convert conversation history to dict format
    conversation_history = [
        {
            "role": msg.role,
            "content": msg.content,
            "timestamp": msg.timestamp.isoformat(),
        }
        for msg in session.conversation_history
    ]
    
    return GetSessionResponse(
        session_id=session.session_id,
        state=session.state,
        collected_data=session.collected_data,
        conversation_history=conversation_history,
        created_at=session.created_at,
        expires_at=session.expires_at,
        user_hash=session.user_hash,
    )


@router.delete(
    "/{session_id}",
    response_model=DeleteSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a session",
    description="Delete a chat session and all its data.",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Session not found",
        },
    },
)
async def delete_session(
    session_id: str,
    repository: Annotated[SessionRepository, Depends(get_session_repository)],
) -> DeleteSessionResponse:
    """
    Delete a chat session.
    
    Permanently removes the session and all associated data from the database.
    This action cannot be undone.
    
    Args:
        session_id: The unique session identifier
        repository: Session repository dependency
        
    Returns:
        DeleteSessionResponse with confirmation message
        
    Raises:
        HTTPException: If session not found
    """
    # Attempt to delete the session
    deleted = await repository.delete(session_id)
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "SessionNotFound",
                "message": f"Session {session_id} not found",
            },
        )
    
    return DeleteSessionResponse(
        session_id=session_id,
        message=f"Session {session_id} has been successfully deleted",
    )

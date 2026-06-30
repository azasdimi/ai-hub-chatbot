"""
Request Persistence Service for saving completed engineering requests.

This service handles the conversion of session data into permanent
request records with proper metadata and versioning.
"""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.core.config import get_settings
from src.data.models.request import RequestDocument, RequestMetadata, RequestStatus
from src.data.models.session import SessionDocument, SessionState
from src.data.repositories.request_repository import RequestRepository
from src.utils.logging import get_logger

logger = get_logger(__name__)


class RequestPersistenceService:
    """
    Service for persisting completed requests to permanent storage.
    
    Responsibilities:
    - Convert session data to request documents
    - Add metadata (versions, timestamps)
    - Save to database
    - Handle errors gracefully
    """
    
    def __init__(
        self,
        request_repository: RequestRepository,
        prompts_config: dict[str, Any],
    ):
        """
        Initialize request persistence service.
        
        Args:
            request_repository: Repository for saving requests
            prompts_config: Prompts configuration (for version tracking)
        """
        self.request_repository = request_repository
        self.prompts_config = prompts_config
        self.settings = get_settings()
    
    async def save_completed_request(
        self,
        session: SessionDocument,
    ) -> RequestDocument:
        """
        Save a completed session as a permanent request.
        
        This is the main entry point for persisting requests.
        Converts session data into a RequestDocument and saves it.
        
        Args:
            session: Completed session with collected data
            
        Returns:
            RequestDocument: Saved request document
            
        Raises:
            ValueError: If session is not completed or missing required data
            Exception: If database save fails
            
        Example:
            >>> request = await service.save_completed_request(session)
            >>> print(f"Request saved: {request.request_id}")
        """
        # Validate session is completed
        if session.state != SessionState.COMPLETED:
            raise ValueError(
                f"Cannot save request from non-completed session. "
                f"Current state: {session.state}"
            )
        
        # Validate required data exists
        if not session.collected_data:
            raise ValueError("Session has no collected data to save")
        
        if not session.user_hash:
            raise ValueError("Session missing user_hash - cannot save request")
        
        logger.info(f"Saving completed request from session: {session.session_id}")
        
        try:
            # Create request document
            request = self._create_request_document(session)
            
            # Save to database
            saved_request = await self.request_repository.create(request)
            
            logger.info(
                f"Request saved successfully: {saved_request.request_id} "
                f"(session: {session.session_id})"
            )
            
            return saved_request
            
        except Exception as e:
            logger.error(
                f"Failed to save request from session {session.session_id}: {e}"
            )
            raise
    
    def _create_request_document(
        self,
        session: SessionDocument,
    ) -> RequestDocument:
        """
        Create a RequestDocument from session data.
        
        Adds metadata including:
        - Unique request ID
        - Prompt version (for tracking changes)
        - Schema version (for data format evolution)
        - Timestamps
        - Session reference
        
        Args:
            session: Session with collected data
            
        Returns:
            RequestDocument: Request ready to be saved
        """
        # Generate unique request ID
        request_id = f"req-{uuid4().hex[:12]}"
        
        # Get version information
        prompt_version = self.prompts_config.get("version", "1.0")
        schema_version = self.prompts_config.get("schema_version", "1.0")
        
        # Create metadata
        metadata = RequestMetadata(
            prompt_version=prompt_version,
            schema_version=schema_version,
            created_at=datetime.now(timezone.utc),
        )
        
        # Create request document
        request = RequestDocument(
            request_id=request_id,
            session_id=session.session_id,
            user_hash=session.user_hash,
            request_data=session.collected_data,
            status=RequestStatus.SUBMITTED,
            created_at=datetime.now(timezone.utc),
            metadata=metadata,
        )
        
        logger.debug(
            f"Created request document: {request_id} "
            f"(prompt_v{prompt_version}, schema_v{schema_version})"
        )
        
        return request
    
    async def get_user_requests(
        self,
        user_hash: str,
        limit: int = 10,
    ) -> list[RequestDocument]:
        """
        Retrieve requests for a specific user.
        
        Useful for showing user their request history.
        
        Args:
            user_hash: User identity hash
            limit: Maximum number of requests to return
            
        Returns:
            list[RequestDocument]: User's requests (most recent first)
        """
        try:
            logger.debug(f"Retrieving requests for user: {user_hash[:8]}...")
            
            requests = await self.request_repository.get_by_user_hash(
                user_hash=user_hash,
            )
            
            # Limit results
            requests = requests[:limit]
            
            logger.debug(f"Retrieved {len(requests)} requests for user")
            return requests
            
        except Exception as e:
            logger.error(f"Failed to retrieve user requests: {e}")
            raise
    
    async def get_request_by_id(
        self,
        request_id: str,
    ) -> RequestDocument | None:
        """
        Retrieve a specific request by ID.
        
        Args:
            request_id: Request identifier
            
        Returns:
            RequestDocument if found, None otherwise
        """
        try:
            logger.debug(f"Retrieving request: {request_id}")
            
            request = await self.request_repository.get_by_id(request_id)
            
            if request:
                logger.debug(f"Request found: {request_id}")
            else:
                logger.debug(f"Request not found: {request_id}")
            
            return request
            
        except Exception as e:
            logger.error(f"Failed to retrieve request {request_id}: {e}")
            raise
    
    def validate_request_data(
        self,
        request_data: dict[str, Any],
    ) -> tuple[bool, list[str]]:
        """
        Validate that request data contains all required fields.
        
        Args:
            request_data: Collected request data
            
        Returns:
            Tuple of (is_valid, missing_fields)
        """
        required_fields = self.prompts_config.get("field_order", [])
        missing_fields = [
            field for field in required_fields
            if field not in request_data or not request_data[field]
        ]
        
        is_valid = len(missing_fields) == 0
        
        if not is_valid:
            logger.warning(f"Request data validation failed. Missing: {missing_fields}")
        
        return is_valid, missing_fields


# Made with Bob
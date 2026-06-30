"""
Unit tests for Request Persistence Service.

Tests saving completed requests, validation, and retrieval.
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from src.data.models.request import RequestDocument, RequestMetadata, RequestStatus
from src.data.models.session import SessionDocument, SessionState
from src.services.request_persistence_service import RequestPersistenceService


@pytest.fixture
def mock_request_repository():
    """Create a mock request repository."""
    repo = MagicMock()
    repo.create = AsyncMock()
    repo.get_by_user_hash = AsyncMock()
    repo.get_by_id = AsyncMock()
    return repo


@pytest.fixture
def prompts_config():
    """Create a sample prompts configuration."""
    return {
        "version": "1.0",
        "schema_version": "1.0",
        "field_order": [
            "request_type",
            "environment",
            "justification",
            "requester_name",
            "employee_id",
        ],
    }


@pytest.fixture
def persistence_service(mock_request_repository, prompts_config):
    """Create a RequestPersistenceService with mocks."""
    return RequestPersistenceService(
        request_repository=mock_request_repository,
        prompts_config=prompts_config,
    )


@pytest.fixture
def completed_session():
    """Create a completed session with all data."""
    return SessionDocument(
        session_id="session-123",
        user_hash="user-hash-abc",
        state=SessionState.COMPLETED,
        collected_data={
            "request_type": "database_access",
            "environment": "production",
            "justification": "Need access for debugging",
            "requester_name": "John Doe",
            "employee_id": "EMP001",
        },
        conversation_history=[],
    )


class TestSaveCompletedRequest:
    """Test saving completed requests."""
    
    @pytest.mark.asyncio
    async def test_save_completed_request_success(
        self,
        persistence_service,
        mock_request_repository,
        completed_session,
    ):
        """Test successful request save."""
        # Arrange
        mock_request_repository.create.return_value = MagicMock(
            request_id="req-123",
            session_id=completed_session.session_id,
        )
        
        # Act
        request = await persistence_service.save_completed_request(completed_session)
        
        # Assert
        mock_request_repository.create.assert_called_once()
        
        # Verify created request has correct data
        call_args = mock_request_repository.create.call_args[0][0]
        assert call_args.session_id == "session-123"
        assert call_args.user_hash == "user-hash-abc"
        assert call_args.request_data == completed_session.collected_data
        assert call_args.status == RequestStatus.SUBMITTED
        assert call_args.metadata.prompt_version == "1.0"
        assert call_args.metadata.schema_version == "1.0"
    
    @pytest.mark.asyncio
    async def test_save_non_completed_session_fails(
        self,
        persistence_service,
        completed_session,
    ):
        """Test that non-completed sessions cannot be saved."""
        # Arrange - change state to ACTIVE
        completed_session.state = SessionState.ACTIVE
        
        # Act & Assert
        with pytest.raises(ValueError, match="non-completed session"):
            await persistence_service.save_completed_request(completed_session)
    
    @pytest.mark.asyncio
    async def test_save_session_without_data_fails(
        self,
        persistence_service,
        completed_session,
    ):
        """Test that sessions without collected data cannot be saved."""
        # Arrange - remove collected data
        completed_session.collected_data = {}
        
        # Act & Assert
        with pytest.raises(ValueError, match="no collected data"):
            await persistence_service.save_completed_request(completed_session)
    
    @pytest.mark.asyncio
    async def test_save_session_without_user_hash_fails(
        self,
        persistence_service,
        completed_session,
    ):
        """Test that sessions without user_hash cannot be saved."""
        # Arrange - remove user_hash
        completed_session.user_hash = None
        
        # Act & Assert
        with pytest.raises(ValueError, match="missing user_hash"):
            await persistence_service.save_completed_request(completed_session)
    
    @pytest.mark.asyncio
    async def test_save_generates_unique_request_id(
        self,
        persistence_service,
        mock_request_repository,
        completed_session,
    ):
        """Test that each save generates a unique request ID."""
        # Arrange
        mock_request_repository.create.return_value = MagicMock()
        
        # Act - save twice
        await persistence_service.save_completed_request(completed_session)
        call1_args = mock_request_repository.create.call_args[0][0]
        request_id_1 = call1_args.request_id
        
        await persistence_service.save_completed_request(completed_session)
        call2_args = mock_request_repository.create.call_args[0][0]
        request_id_2 = call2_args.request_id
        
        # Assert - IDs are different
        assert request_id_1 != request_id_2
        assert request_id_1.startswith("req-")
        assert request_id_2.startswith("req-")


class TestCreateRequestDocument:
    """Test request document creation."""
    
    def test_create_request_document_includes_metadata(
        self,
        persistence_service,
        completed_session,
    ):
        """Test that created request includes proper metadata."""
        # Act
        request = persistence_service._create_request_document(completed_session)
        
        # Assert
        assert request.metadata.prompt_version == "1.0"
        assert request.metadata.schema_version == "1.0"
        assert isinstance(request.metadata.created_at, datetime)
        assert request.metadata.created_at.tzinfo is not None  # Has timezone
    
    def test_create_request_document_sets_status(
        self,
        persistence_service,
        completed_session,
    ):
        """Test that new requests have SUBMITTED status."""
        # Act
        request = persistence_service._create_request_document(completed_session)
        
        # Assert
        assert request.status == RequestStatus.SUBMITTED
    
    def test_create_request_document_preserves_data(
        self,
        persistence_service,
        completed_session,
    ):
        """Test that request data is preserved from session."""
        # Act
        request = persistence_service._create_request_document(completed_session)
        
        # Assert
        assert request.request_data == completed_session.collected_data
        assert request.user_hash == completed_session.user_hash
        assert request.session_id == completed_session.session_id


class TestGetUserRequests:
    """Test retrieving user requests."""
    
    @pytest.mark.asyncio
    async def test_get_user_requests_success(
        self,
        persistence_service,
        mock_request_repository,
    ):
        """Test successful retrieval of user requests."""
        # Arrange
        mock_requests = [
            MagicMock(request_id=f"req-{i}") for i in range(5)
        ]
        mock_request_repository.get_by_user_hash.return_value = mock_requests
        
        # Act
        requests = await persistence_service.get_user_requests("user-hash-abc")
        
        # Assert
        assert len(requests) == 5
        mock_request_repository.get_by_user_hash.assert_called_once_with(
            user_hash="user-hash-abc"
        )
    
    @pytest.mark.asyncio
    async def test_get_user_requests_respects_limit(
        self,
        persistence_service,
        mock_request_repository,
    ):
        """Test that limit parameter is respected."""
        # Arrange - return 20 requests
        mock_requests = [
            MagicMock(request_id=f"req-{i}") for i in range(20)
        ]
        mock_request_repository.get_by_user_hash.return_value = mock_requests
        
        # Act - request only 5
        requests = await persistence_service.get_user_requests(
            "user-hash-abc",
            limit=5
        )
        
        # Assert - only 5 returned
        assert len(requests) == 5
    
    @pytest.mark.asyncio
    async def test_get_user_requests_empty(
        self,
        persistence_service,
        mock_request_repository,
    ):
        """Test retrieval when user has no requests."""
        # Arrange
        mock_request_repository.get_by_user_hash.return_value = []
        
        # Act
        requests = await persistence_service.get_user_requests("user-hash-abc")
        
        # Assert
        assert len(requests) == 0


class TestGetRequestById:
    """Test retrieving specific requests."""
    
    @pytest.mark.asyncio
    async def test_get_request_by_id_found(
        self,
        persistence_service,
        mock_request_repository,
    ):
        """Test successful retrieval of request by ID."""
        # Arrange
        mock_request = MagicMock(request_id="req-123")
        mock_request_repository.get_by_id.return_value = mock_request
        
        # Act
        request = await persistence_service.get_request_by_id("req-123")
        
        # Assert
        assert request is not None
        assert request.request_id == "req-123"
        mock_request_repository.get_by_id.assert_called_once_with("req-123")
    
    @pytest.mark.asyncio
    async def test_get_request_by_id_not_found(
        self,
        persistence_service,
        mock_request_repository,
    ):
        """Test retrieval when request doesn't exist."""
        # Arrange
        mock_request_repository.get_by_id.return_value = None
        
        # Act
        request = await persistence_service.get_request_by_id("nonexistent")
        
        # Assert
        assert request is None


class TestValidateRequestData:
    """Test request data validation."""
    
    def test_validate_complete_data(
        self,
        persistence_service,
    ):
        """Test validation of complete request data."""
        # Arrange
        complete_data = {
            "request_type": "database_access",
            "environment": "production",
            "justification": "Need access",
            "requester_name": "John Doe",
            "employee_id": "EMP001",
        }
        
        # Act
        is_valid, missing = persistence_service.validate_request_data(complete_data)
        
        # Assert
        assert is_valid is True
        assert len(missing) == 0
    
    def test_validate_incomplete_data(
        self,
        persistence_service,
    ):
        """Test validation of incomplete request data."""
        # Arrange
        incomplete_data = {
            "request_type": "database_access",
            "environment": "production",
            # Missing: justification, requester_name, employee_id
        }
        
        # Act
        is_valid, missing = persistence_service.validate_request_data(incomplete_data)
        
        # Assert
        assert is_valid is False
        assert len(missing) == 3
        assert "justification" in missing
        assert "requester_name" in missing
        assert "employee_id" in missing
    
    def test_validate_empty_data(
        self,
        persistence_service,
    ):
        """Test validation of empty request data."""
        # Act
        is_valid, missing = persistence_service.validate_request_data({})
        
        # Assert
        assert is_valid is False
        assert len(missing) == 5  # All fields missing


# Made with Bob
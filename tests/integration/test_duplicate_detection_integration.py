"""
Integration tests for duplicate detection in conversation flow.

Tests the complete flow from conversation completion through duplicate
detection and user confirmation.
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.data.models.request import RequestDocument, RequestMetadata, RequestStatus
from src.data.models.session import Message, SessionDocument, SessionState
from src.llm.client import LLMResponse
from src.services.conversation_service import ConversationService
from src.services.duplicate_detection_service import DuplicateDetectionService


@pytest.fixture
def mock_llm_client():
    """Create a mock LLM client."""
    client = MagicMock()
    client.generate = AsyncMock()
    return client


@pytest.fixture
def mock_request_repository():
    """Create a mock request repository."""
    repo = MagicMock()
    repo.get_by_user_hash = AsyncMock()
    return repo


@pytest.fixture
def prompts_config():
    """Load actual prompts configuration."""
    import yaml
    with open("config/prompts.yaml", "r") as f:
        return yaml.safe_load(f)


@pytest.fixture
def duplicate_detection_service(mock_llm_client, mock_request_repository, prompts_config):
    """Create duplicate detection service with mocks."""
    return DuplicateDetectionService(
        llm_client=mock_llm_client,
        request_repository=mock_request_repository,
        prompts=prompts_config,
    )


@pytest.fixture
def conversation_service(mock_llm_client, duplicate_detection_service):
    """Create conversation service with duplicate detection."""
    return ConversationService(
        llm_client=mock_llm_client,
        duplicate_detection_service=duplicate_detection_service,
    )


@pytest.fixture
def completed_session():
    """Create a session with all fields collected."""
    return SessionDocument(
        session_id="test-session-123",
        user_hash="test-user-hash-abc",
        state=SessionState.ACTIVE,
        collected_data={
            "request_type": "database_access",
            "environment": "production",
            "justification": "Need access for debugging",
            "requester_name": "John Doe",
            "employee_id": "EMP001",
        },
        conversation_history=[],
    )


@pytest.fixture
def existing_duplicate_request():
    """Create an existing request that matches the current one."""
    return RequestDocument(
        request_id="req-existing-123",
        session_id="old-session-456",
        user_hash="test-user-hash-abc",
        status=RequestStatus.SUBMITTED,
        request_data={
            "request_type": "database_access",
            "environment": "production",
            "justification": "Need access for debugging",
            "requester_name": "John Doe",
            "employee_id": "EMP001",
        },
        created_at=datetime.now(timezone.utc),
        metadata=RequestMetadata(
            prompt_version="1.0",
            schema_version="1.0",
            created_at=datetime.now(timezone.utc),
        ),
    )


class TestDuplicateDetectionIntegration:
    """Test duplicate detection integration in conversation flow."""
    
    @pytest.mark.asyncio
    async def test_no_duplicate_found_completes_normally(
        self,
        conversation_service,
        completed_session,
        mock_request_repository,
        mock_llm_client,
    ):
        """Test that conversation completes normally when no duplicate found."""
        # Arrange - no previous requests
        mock_request_repository.get_by_user_hash.return_value = []
        
        # Mock field extraction (returns empty since all fields collected)
        mock_llm_client.generate.return_value = LLMResponse(
            content="{}",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        # Act
        response, updated_data, pending_duplicate = await conversation_service.process_message(
            session=completed_session,
            user_message="That's all the information",
        )
        
        # Assert
        assert pending_duplicate is None
        assert "Thank you" in response or "received" in response.lower()
        assert len(updated_data) == 5
    
    @pytest.mark.asyncio
    async def test_duplicate_found_requests_confirmation(
        self,
        duplicate_detection_service,
        completed_session,
        mock_request_repository,
        existing_duplicate_request,
        mock_llm_client,
    ):
        """Test that duplicate detection service finds duplicates correctly."""
        # Arrange - return existing request from repository
        mock_request_repository.get_by_user_hash.return_value = [existing_duplicate_request]
        
        # Mock LLM to return SIMILAR for duplicate comparison
        mock_llm_client.generate.return_value = LLMResponse(
            content="SIMILAR",
            model="test",
            usage={},
        )
        
        # Act - call duplicate detection directly
        is_duplicate, duplicate_request = await duplicate_detection_service.check_for_duplicates(
            user_hash=completed_session.user_hash,
            request_data=completed_session.collected_data,
        )
        
        # Assert
        assert is_duplicate is True
        assert duplicate_request is not None
        assert duplicate_request.request_id == "req-existing-123"
        
        # Test confirmation message generation
        confirmation_msg = duplicate_detection_service.create_duplicate_confirmation_message(
            duplicate_request
        )
        assert "similar" in confirmation_msg.lower() or "found" in confirmation_msg.lower()
        assert "yes" in confirmation_msg.lower() or "no" in confirmation_msg.lower()
    
    @pytest.mark.asyncio
    async def test_user_confirms_duplicate_proceeds(
        self,
        conversation_service,
    ):
        """Test that user confirmation allows duplicate to proceed."""
        # Act
        should_proceed, response = conversation_service.handle_duplicate_confirmation(
            user_response="yes",
        )
        
        # Assert
        assert should_proceed is True
        assert "proceed" in response.lower()
    
    @pytest.mark.asyncio
    async def test_user_declines_duplicate_resets(
        self,
        conversation_service,
    ):
        """Test that user declining duplicate resets conversation."""
        # Act
        should_proceed, response = conversation_service.handle_duplicate_confirmation(
            user_response="no",
        )
        
        # Assert
        assert should_proceed is False
        assert "start fresh" in response.lower() or "new" in response.lower()
    
    @pytest.mark.asyncio
    async def test_unclear_response_asks_again(
        self,
        conversation_service,
    ):
        """Test that unclear response prompts for clarification."""
        # Act
        should_proceed, response = conversation_service.handle_duplicate_confirmation(
            user_response="maybe later",
        )
        
        # Assert
        assert should_proceed is False
        assert "didn't quite understand" in response.lower()
    
    @pytest.mark.asyncio
    async def test_duplicate_detection_disabled_when_no_service(
        self,
        mock_llm_client,
        completed_session,
    ):
        """Test that duplicate detection is skipped when service not provided."""
        # Arrange - create service without duplicate detection
        service = ConversationService(
            llm_client=mock_llm_client,
            duplicate_detection_service=None,  # No duplicate detection
        )
        
        mock_llm_client.generate.return_value = LLMResponse(
            content="{}",
            model="test",
            usage={},
        )
        
        # Act
        response, updated_data, pending_duplicate = await service.process_message(
            session=completed_session,
            user_message="Done",
        )
        
        # Assert
        assert pending_duplicate is None
        assert "Thank you" in response or "received" in response.lower()
    
    @pytest.mark.asyncio
    async def test_duplicate_detection_skipped_without_user_hash(
        self,
        conversation_service,
        completed_session,
        mock_llm_client,
    ):
        """Test that duplicate detection is skipped when session has no user_hash."""
        # Arrange - remove user hash
        completed_session.user_hash = None
        
        mock_llm_client.generate.return_value = LLMResponse(
            content="{}",
            model="test",
            usage={},
        )
        
        # Act
        response, updated_data, pending_duplicate = await conversation_service.process_message(
            session=completed_session,
            user_message="Done",
        )
        
        # Assert
        assert pending_duplicate is None


class TestDuplicateConfirmationVariations:
    """Test various user responses to duplicate confirmation."""
    
    @pytest.mark.parametrize("affirmative_response", [
        "yes",
        "y",
        "yeah",
        "yep",
        "sure",
        "ok",
        "okay",
        "Yes, proceed",
        "Sure, continue",
    ])
    def test_affirmative_responses(self, conversation_service, affirmative_response):
        """Test that various affirmative responses are recognized."""
        should_proceed, _ = conversation_service.handle_duplicate_confirmation(
            affirmative_response
        )
        assert should_proceed is True
    
    @pytest.mark.parametrize("negative_response", [
        "no",
        "n",
        "nope",
        "cancel",
        "stop",
        "No, don't submit",
        "Cancel this",
    ])
    def test_negative_responses(self, conversation_service, negative_response):
        """Test that various negative responses are recognized."""
        should_proceed, response = conversation_service.handle_duplicate_confirmation(
            negative_response
        )
        assert should_proceed is False
        assert "didn't quite understand" not in response.lower()


# Made with Bob
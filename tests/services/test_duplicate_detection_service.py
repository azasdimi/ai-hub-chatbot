"""
Unit tests for DuplicateDetectionService.

Tests duplicate detection logic with mocked LLM and repository.
"""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

from src.data.models.request import RequestDocument, RequestStatus
from src.llm.client import LLMResponse
from src.services.duplicate_detection_service import DuplicateDetectionService


@pytest.fixture
def mock_llm_client():
    """Create a mock LLM client."""
    client = AsyncMock()
    client.generate = AsyncMock()
    return client


@pytest.fixture
def mock_request_repository():
    """Create a mock request repository."""
    repo = AsyncMock()
    repo.get_by_user_hash = AsyncMock()
    return repo


@pytest.fixture
def mock_prompts():
    """Create mock prompts configuration."""
    return {
        "system_prompt": "You are a helpful assistant.",
        "duplicate_check_prompt": (
            "Compare these requests:\n"
            "Previous: {prev_request_type} in {prev_environment} - {prev_justification} ({prev_date})\n"
            "Current: {curr_request_type} in {curr_environment} - {curr_justification}\n"
            "Respond with SIMILAR or DIFFERENT"
        ),
        "duplicate_confirmation_prompt": (
            "Found similar request from {previous_date}:\n"
            "- Type: {request_type}\n"
            "- Environment: {environment}\n"
            "- Justification: {justification}\n"
            "Proceed anyway? (yes/no)"
        ),
        "conversation_config": {
            "duplicate_check_days": 30
        }
    }


@pytest.fixture
def duplicate_service(mock_llm_client, mock_request_repository, mock_prompts):
    """Create duplicate detection service with mocks."""
    return DuplicateDetectionService(
        llm_client=mock_llm_client,
        request_repository=mock_request_repository,
        prompts=mock_prompts,
    )


@pytest.fixture
def sample_request_data():
    """Create sample request data."""
    return {
        "request_type": "infrastructure-provisioning",
        "environment": "production",
        "justification": "Need to scale for Q4 launch",
        "requester_name": "John Smith",
        "employee_id": "EMP12345",
    }


@pytest.fixture
def sample_previous_request():
    """Create a sample previous request document."""
    return RequestDocument(
        request_id="req-123",
        session_id="sess-123",
        user_hash="abc123",
        request_data={
            "request_type": "infrastructure-provisioning",
            "environment": "production",
            "justification": "Need to scale for Q4 launch",
            "requester_name": "John Smith",
            "employee_id": "EMP12345",
        },
        status=RequestStatus.SUBMITTED,
        created_at=datetime.now(timezone.utc) - timedelta(days=5),
    )


class TestCheckForDuplicates:
    """Test main duplicate detection logic."""
    
    @pytest.mark.asyncio
    async def test_no_previous_requests(
        self,
        duplicate_service,
        mock_request_repository,
        sample_request_data,
    ):
        """Test when user has no previous requests."""
        # Mock: No previous requests
        mock_request_repository.get_by_user_hash.return_value = []
        
        is_dup, dup_req = await duplicate_service.check_for_duplicates(
            user_hash="abc123",
            request_data=sample_request_data,
        )
        
        assert is_dup is False
        assert dup_req is None
        mock_request_repository.get_by_user_hash.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_duplicate_found(
        self,
        duplicate_service,
        mock_llm_client,
        mock_request_repository,
        sample_request_data,
        sample_previous_request,
    ):
        """Test when duplicate is found."""
        # Mock: One previous request
        mock_request_repository.get_by_user_hash.return_value = [sample_previous_request]
        
        # Mock: LLM says they're similar
        mock_llm_client.generate.return_value = LLMResponse(
            content="SIMILAR",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        is_dup, dup_req = await duplicate_service.check_for_duplicates(
            user_hash="abc123",
            request_data=sample_request_data,
        )
        
        assert is_dup is True
        assert dup_req == sample_previous_request
        mock_llm_client.generate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_no_duplicate_found(
        self,
        duplicate_service,
        mock_llm_client,
        mock_request_repository,
        sample_request_data,
        sample_previous_request,
    ):
        """Test when previous requests exist but aren't duplicates."""
        # Mock: One previous request
        mock_request_repository.get_by_user_hash.return_value = [sample_previous_request]
        
        # Mock: LLM says they're different
        mock_llm_client.generate.return_value = LLMResponse(
            content="DIFFERENT",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        is_dup, dup_req = await duplicate_service.check_for_duplicates(
            user_hash="abc123",
            request_data=sample_request_data,
        )
        
        assert is_dup is False
        assert dup_req is None
    
    @pytest.mark.asyncio
    async def test_multiple_previous_requests_first_is_duplicate(
        self,
        duplicate_service,
        mock_llm_client,
        mock_request_repository,
        sample_request_data,
        sample_previous_request,
    ):
        """Test with multiple previous requests, first is duplicate."""
        # Create multiple previous requests
        req1 = sample_previous_request
        req2 = RequestDocument(
            request_id="req-456",
            session_id="sess-456",
            user_hash="abc123",
            request_data={
                "request_type": "service-deployment",
                "environment": "staging",
                "justification": "Different request",
            },
            status=RequestStatus.SUBMITTED,
            created_at=datetime.now(timezone.utc) - timedelta(days=10),
        )
        
        mock_request_repository.get_by_user_hash.return_value = [req1, req2]
        
        # Mock: First comparison says SIMILAR
        mock_llm_client.generate.return_value = LLMResponse(
            content="SIMILAR",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        is_dup, dup_req = await duplicate_service.check_for_duplicates(
            user_hash="abc123",
            request_data=sample_request_data,
        )
        
        assert is_dup is True
        assert dup_req == req1
        # Should only call LLM once (stops at first duplicate)
        assert mock_llm_client.generate.call_count == 1
    
    @pytest.mark.asyncio
    async def test_multiple_previous_requests_second_is_duplicate(
        self,
        duplicate_service,
        mock_llm_client,
        mock_request_repository,
        sample_request_data,
        sample_previous_request,
    ):
        """Test with multiple previous requests, second is duplicate."""
        req1 = RequestDocument(
            request_id="req-456",
            session_id="sess-456",
            user_hash="abc123",
            request_data={
                "request_type": "service-deployment",
                "environment": "staging",
                "justification": "Different request",
            },
            status=RequestStatus.SUBMITTED,
            created_at=datetime.now(timezone.utc) - timedelta(days=10),
        )
        req2 = sample_previous_request
        
        mock_request_repository.get_by_user_hash.return_value = [req1, req2]
        
        # Mock: First DIFFERENT, second SIMILAR
        mock_llm_client.generate.side_effect = [
            LLMResponse(content="DIFFERENT", model="test", usage={}),
            LLMResponse(content="SIMILAR", model="test", usage={}),
        ]
        
        is_dup, dup_req = await duplicate_service.check_for_duplicates(
            user_hash="abc123",
            request_data=sample_request_data,
        )
        
        assert is_dup is True
        assert dup_req == req2
        assert mock_llm_client.generate.call_count == 2


class TestCompareRequests:
    """Test LLM-based request comparison."""
    
    @pytest.mark.asyncio
    async def test_compare_similar_requests(
        self,
        duplicate_service,
        mock_llm_client,
        sample_request_data,
        sample_previous_request,
    ):
        """Test comparing similar requests."""
        mock_llm_client.generate.return_value = LLMResponse(
            content="SIMILAR",
            model="test-model",
            usage={},
        )
        
        is_similar = await duplicate_service._compare_requests(
            current_request=sample_request_data,
            previous_request=sample_previous_request,
        )
        
        assert is_similar is True
    
    @pytest.mark.asyncio
    async def test_compare_different_requests(
        self,
        duplicate_service,
        mock_llm_client,
        sample_request_data,
        sample_previous_request,
    ):
        """Test comparing different requests."""
        mock_llm_client.generate.return_value = LLMResponse(
            content="DIFFERENT",
            model="test-model",
            usage={},
        )
        
        is_similar = await duplicate_service._compare_requests(
            current_request=sample_request_data,
            previous_request=sample_previous_request,
        )
        
        assert is_similar is False
    
    @pytest.mark.asyncio
    async def test_compare_case_insensitive(
        self,
        duplicate_service,
        mock_llm_client,
        sample_request_data,
        sample_previous_request,
    ):
        """Test that comparison is case-insensitive."""
        # LLM returns lowercase
        mock_llm_client.generate.return_value = LLMResponse(
            content="similar",
            model="test-model",
            usage={},
        )
        
        is_similar = await duplicate_service._compare_requests(
            current_request=sample_request_data,
            previous_request=sample_previous_request,
        )
        
        assert is_similar is True
    
    @pytest.mark.asyncio
    async def test_compare_with_extra_text(
        self,
        duplicate_service,
        mock_llm_client,
        sample_request_data,
        sample_previous_request,
    ):
        """Test that comparison handles extra text in response."""
        mock_llm_client.generate.return_value = LLMResponse(
            content="These requests are SIMILAR in nature.",
            model="test-model",
            usage={},
        )
        
        is_similar = await duplicate_service._compare_requests(
            current_request=sample_request_data,
            previous_request=sample_previous_request,
        )
        
        assert is_similar is True
    
    @pytest.mark.asyncio
    async def test_compare_llm_error(
        self,
        duplicate_service,
        mock_llm_client,
        sample_request_data,
        sample_previous_request,
    ):
        """Test that LLM errors are handled gracefully."""
        mock_llm_client.generate.side_effect = Exception("LLM error")
        
        is_similar = await duplicate_service._compare_requests(
            current_request=sample_request_data,
            previous_request=sample_previous_request,
        )
        
        # Should return False on error (no false positives)
        assert is_similar is False


class TestConfirmationMessage:
    """Test duplicate confirmation message generation."""
    
    def test_create_confirmation_message(
        self,
        duplicate_service,
        sample_previous_request,
    ):
        """Test creating confirmation message."""
        message = duplicate_service.create_duplicate_confirmation_message(
            duplicate_request=sample_previous_request,
        )
        
        assert "infrastructure-provisioning" in message
        assert "production" in message
        assert "Q4 launch" in message
        assert isinstance(message, str)
        assert len(message) > 0


class TestRequestFingerprint:
    """Test request fingerprint extraction."""
    
    def test_extract_fingerprint(self, duplicate_service, sample_request_data):
        """Test extracting request fingerprint."""
        fingerprint = duplicate_service.extract_request_fingerprint(sample_request_data)
        
        assert "request_type" in fingerprint
        assert "environment" in fingerprint
        assert "justification" in fingerprint
        assert "requester_name" not in fingerprint  # Not part of fingerprint
        assert "employee_id" not in fingerprint  # Not part of fingerprint
    
    def test_fingerprint_values(self, duplicate_service, sample_request_data):
        """Test fingerprint contains correct values."""
        fingerprint = duplicate_service.extract_request_fingerprint(sample_request_data)
        
        assert fingerprint["request_type"] == "infrastructure-provisioning"
        assert fingerprint["environment"] == "production"
        assert fingerprint["justification"] == "Need to scale for Q4 launch"


class TestUserRequestCount:
    """Test user request counting."""
    
    @pytest.mark.asyncio
    async def test_get_request_count_zero(
        self,
        duplicate_service,
        mock_request_repository,
    ):
        """Test counting when user has no requests."""
        mock_request_repository.get_by_user_hash.return_value = []
        
        count = await duplicate_service.get_user_request_count(
            user_hash="abc123",
            days=30,
        )
        
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_get_request_count_multiple(
        self,
        duplicate_service,
        mock_request_repository,
        sample_previous_request,
    ):
        """Test counting multiple requests."""
        mock_request_repository.get_by_user_hash.return_value = [
            sample_previous_request,
            sample_previous_request,
            sample_previous_request,
        ]
        
        count = await duplicate_service.get_user_request_count(
            user_hash="abc123",
            days=30,
        )
        
        assert count == 3


class TestRecentRequestsSummary:
    """Test recent requests summary."""
    
    @pytest.mark.asyncio
    async def test_get_summary_empty(
        self,
        duplicate_service,
        mock_request_repository,
    ):
        """Test summary when no requests."""
        mock_request_repository.get_by_user_hash.return_value = []
        
        summary = await duplicate_service.get_recent_requests_summary(
            user_hash="abc123",
            limit=5,
        )
        
        assert summary == []
    
    @pytest.mark.asyncio
    async def test_get_summary_single(
        self,
        duplicate_service,
        mock_request_repository,
        sample_previous_request,
    ):
        """Test summary with single request."""
        mock_request_repository.get_by_user_hash.return_value = [sample_previous_request]
        
        summary = await duplicate_service.get_recent_requests_summary(
            user_hash="abc123",
            limit=5,
        )
        
        assert len(summary) == 1
        assert summary[0]["request_id"] == "req-123"
        assert summary[0]["request_type"] == "infrastructure-provisioning"
        assert summary[0]["environment"] == "production"
        assert "created_at" in summary[0]
        assert "status" in summary[0]
    
    @pytest.mark.asyncio
    async def test_get_summary_respects_limit(
        self,
        duplicate_service,
        mock_request_repository,
        sample_previous_request,
    ):
        """Test that summary respects limit."""
        # Create 10 requests
        requests = [sample_previous_request] * 10
        mock_request_repository.get_by_user_hash.return_value = requests
        
        summary = await duplicate_service.get_recent_requests_summary(
            user_hash="abc123",
            limit=3,
        )
        
        assert len(summary) == 3


# Made with Bob
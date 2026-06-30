"""
Unit tests for ConversationService.

Tests conversation flow orchestration, field extraction,
and state management with mocked LLM client.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from src.data.models.session import Message, SessionDocument, SessionState
from src.llm.client import LLMResponse
from src.services.conversation_service import ConversationService


@pytest.fixture
def mock_llm_client():
    """Create a mock LLM client."""
    client = AsyncMock()
    client.generate = AsyncMock()
    return client


@pytest.fixture
def conversation_service(mock_llm_client):
    """Create a conversation service with mocked LLM client."""
    return ConversationService(
        llm_client=mock_llm_client,
        prompts_path="config/prompts.yaml"
    )


@pytest.fixture
def sample_session():
    """Create a sample session document."""
    return SessionDocument(
        session_id="test-session-123",
        user_hash=None,
        state=SessionState.ACTIVE,
        collected_data={},
        conversation_history=[
            Message(
                role="assistant",
                content="Hello! What type of request do you need?",
                timestamp=datetime.now(timezone.utc),
            )
        ],
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc),
    )


class TestConversationServiceInitialization:
    """Test conversation service initialization."""
    
    def test_init_loads_prompts(self, mock_llm_client):
        """Test that service loads prompts from YAML file."""
        service = ConversationService(
            llm_client=mock_llm_client,
            prompts_path="config/prompts.yaml"
        )
        
        assert service.prompts is not None
        assert "system_prompt" in service.prompts
        assert "field_order" in service.prompts
        assert len(service.field_order) == 5  # 5 fields to collect
    
    def test_init_sets_field_order(self, conversation_service):
        """Test that field order is correctly set."""
        expected_order = [
            "request_type",
            "environment",
            "justification",
            "requester_name",
            "employee_id"
        ]
        assert conversation_service.field_order == expected_order


class TestFieldExtraction:
    """Test field extraction from user messages."""
    
    @pytest.mark.asyncio
    async def test_extract_single_field(self, conversation_service, mock_llm_client, sample_session):
        """Test extracting a single field from user message."""
        # Mock LLM response with extracted field
        mock_llm_client.generate.return_value = LLMResponse(
            content='{"request_type": "infrastructure-provisioning"}',
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        extracted = await conversation_service._extract_fields(
            user_message="I need infrastructure provisioning",
            conversation_history=sample_session.conversation_history,
            collected_data={},
        )
        
        assert extracted == {"request_type": "infrastructure-provisioning"}
        mock_llm_client.generate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_extract_multiple_fields(self, conversation_service, mock_llm_client, sample_session):
        """Test extracting multiple fields from one message."""
        mock_llm_client.generate.return_value = LLMResponse(
            content='{"request_type": "service-deployment", "environment": "production"}',
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        extracted = await conversation_service._extract_fields(
            user_message="I need service deployment in production",
            conversation_history=sample_session.conversation_history,
            collected_data={},
        )
        
        assert "request_type" in extracted
        assert "environment" in extracted
    
    @pytest.mark.asyncio
    async def test_extract_no_fields(self, conversation_service, mock_llm_client, sample_session):
        """Test when no fields can be extracted."""
        mock_llm_client.generate.return_value = LLMResponse(
            content='{}',
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        extracted = await conversation_service._extract_fields(
            user_message="Hello",
            conversation_history=sample_session.conversation_history,
            collected_data={},
        )
        
        assert extracted == {}
    
    @pytest.mark.asyncio
    async def test_extract_handles_llm_error(self, conversation_service, mock_llm_client, sample_session):
        """Test graceful handling of LLM errors during extraction."""
        mock_llm_client.generate.side_effect = Exception("LLM error")
        
        extracted = await conversation_service._extract_fields(
            user_message="I need infrastructure provisioning",
            conversation_history=sample_session.conversation_history,
            collected_data={},
        )
        
        # Should return empty dict on error (graceful degradation)
        assert extracted == {}


class TestJSONParsing:
    """Test JSON parsing from LLM responses."""
    
    def test_parse_plain_json(self, conversation_service):
        """Test parsing plain JSON."""
        content = '{"field": "value"}'
        result = conversation_service._parse_json_response(content)
        assert result == {"field": "value"}
    
    def test_parse_markdown_json(self, conversation_service):
        """Test parsing JSON wrapped in markdown code block."""
        content = '```json\n{"field": "value"}\n```'
        result = conversation_service._parse_json_response(content)
        assert result == {"field": "value"}
    
    def test_parse_markdown_without_language(self, conversation_service):
        """Test parsing JSON in code block without language specifier."""
        content = '```\n{"field": "value"}\n```'
        result = conversation_service._parse_json_response(content)
        assert result == {"field": "value"}
    
    def test_parse_invalid_json(self, conversation_service):
        """Test handling of invalid JSON."""
        content = 'This is not JSON'
        result = conversation_service._parse_json_response(content)
        assert result == {}


class TestNextQuestionGeneration:
    """Test next question generation."""
    
    @pytest.mark.asyncio
    async def test_generate_first_question(self, conversation_service, mock_llm_client, sample_session):
        """Test generating the first question."""
        mock_llm_client.generate.return_value = LLMResponse(
            content="What type of request do you need?",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        question = await conversation_service._generate_next_question(
            collected_data={},
            last_message="Hello",
            conversation_history=sample_session.conversation_history,
        )
        
        assert len(question) > 0
        mock_llm_client.generate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_generate_subsequent_question(self, conversation_service, mock_llm_client, sample_session):
        """Test generating question after collecting some fields."""
        mock_llm_client.generate.return_value = LLMResponse(
            content="Which environment is this for?",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        question = await conversation_service._generate_next_question(
            collected_data={"request_type": "infrastructure-provisioning"},
            last_message="infrastructure provisioning",
            conversation_history=sample_session.conversation_history,
        )
        
        assert len(question) > 0
    
    @pytest.mark.asyncio
    async def test_fallback_to_default_question(self, conversation_service, mock_llm_client, sample_session):
        """Test fallback to default question if LLM fails."""
        mock_llm_client.generate.side_effect = Exception("LLM error")
        
        question = await conversation_service._generate_next_question(
            collected_data={},
            last_message="Hello",
            conversation_history=sample_session.conversation_history,
        )
        
        # Should return default question for first field (request_type)
        assert "request" in question.lower() or "type" in question.lower()


class TestCompletionDetection:
    """Test completion detection logic."""
    
    def test_is_complete_all_fields(self, conversation_service):
        """Test completion when all fields are collected."""
        collected_data = {
            "request_type": "infrastructure-provisioning",
            "environment": "production",
            "justification": "Need to scale for Q4 launch",
            "requester_name": "John Smith",
            "employee_id": "EMP12345",
        }
        
        assert conversation_service._is_complete(collected_data) is True
    
    def test_is_complete_missing_fields(self, conversation_service):
        """Test completion when fields are missing."""
        collected_data = {
            "request_type": "infrastructure-provisioning",
            "environment": "production",
        }
        
        assert conversation_service._is_complete(collected_data) is False
    
    def test_is_complete_empty(self, conversation_service):
        """Test completion with no fields collected."""
        assert conversation_service._is_complete({}) is False


class TestCompletionMessage:
    """Test completion message generation."""
    
    def test_generate_completion_message(self, conversation_service):
        """Test generating completion message with all fields."""
        collected_data = {
            "request_type": "infrastructure-provisioning",
            "environment": "production",
            "justification": "Need to scale for Q4 launch",
            "requester_name": "John Smith",
            "employee_id": "EMP12345",
        }
        
        message = conversation_service._generate_completion_message(collected_data)
        
        assert "infrastructure-provisioning" in message
        assert "production" in message
        assert "John Smith" in message
        assert "EMP12345" in message


class TestProcessMessage:
    """Test main message processing flow."""
    
    @pytest.mark.asyncio
    async def test_process_first_message(self, conversation_service, mock_llm_client, sample_session):
        """Test processing the first user message."""
        # Mock extraction
        mock_llm_client.generate.side_effect = [
            # Extraction response
            LLMResponse(
                content='{"request_type": "infrastructure-provisioning"}',
                model="test-model",
                usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            ),
            # Next question response
            LLMResponse(
                content="Great! Which environment is this for?",
                model="test-model",
                usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            ),
        ]
        
        response, updated_data, pending_duplicate = await conversation_service.process_message(
            session=sample_session,
            user_message="I need infrastructure provisioning",
        )
        
        assert "request_type" in updated_data
        assert updated_data["request_type"] == "infrastructure-provisioning"
        assert len(response) > 0
        assert pending_duplicate is None  # No duplicate in this test
    
    @pytest.mark.asyncio
    async def test_process_completion(self, conversation_service, mock_llm_client, sample_session):
        """Test processing when all fields are collected."""
        # Set up session with almost all fields
        sample_session.collected_data = {
            "request_type": "infrastructure-provisioning",
            "environment": "production",
            "justification": "Q4 launch",
            "requester_name": "John Smith",
        }
        
        # Mock extraction of final field
        mock_llm_client.generate.return_value = LLMResponse(
            content='{"employee_id": "EMP12345"}',
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
        
        response, updated_data, pending_duplicate = await conversation_service.process_message(
            session=sample_session,
            user_message="EMP12345",
        )
        
        # Should have all fields
        assert len(updated_data) == 5
        assert "employee_id" in updated_data
        assert pending_duplicate is None  # No duplicate detection service in this test
        # Response should be completion message
        assert "thank" in response.lower() or "submitted" in response.lower()


class TestHelperMethods:
    """Test helper methods."""
    
    def test_get_next_field(self, conversation_service):
        """Test getting next field to collect."""
        collected_data = {"request_type": "infrastructure-provisioning"}
        next_field = conversation_service.get_next_field(collected_data)
        assert next_field == "environment"
    
    def test_get_next_field_all_collected(self, conversation_service):
        """Test getting next field when all are collected."""
        collected_data = {
            "request_type": "infrastructure-provisioning",
            "environment": "production",
            "justification": "Q4 launch",
            "requester_name": "John Smith",
            "employee_id": "EMP12345",
        }
        next_field = conversation_service.get_next_field(collected_data)
        assert next_field is None
    
    def test_get_field_question(self, conversation_service):
        """Test getting default question for a field."""
        question = conversation_service.get_field_question("request_type")
        assert len(question) > 0
        assert "request" in question.lower() or "type" in question.lower()
    
    def test_get_completion_percentage(self, conversation_service):
        """Test calculating completion percentage."""
        # No fields collected
        assert conversation_service.get_completion_percentage({}) == 0.0
        
        # 2 out of 5 fields
        collected = {"request_type": "test", "environment": "test"}
        assert conversation_service.get_completion_percentage(collected) == 40.0
        
        # All fields collected
        all_fields = {
            "request_type": "test",
            "environment": "test",
            "justification": "test",
            "requester_name": "test",
            "employee_id": "test",
        }
        assert conversation_service.get_completion_percentage(all_fields) == 100.0


# Made with Bob
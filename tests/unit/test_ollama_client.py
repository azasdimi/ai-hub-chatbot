"""Unit tests for OllamaClient."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ConnectError, HTTPStatusError, Response, TimeoutException

from src.core.exceptions import LLMConnectionError, LLMResponseError, LLMTimeoutError
from src.llm.client import LLMResponse
from src.llm.ollama_client import OllamaClient


@pytest.fixture
def mock_httpx_client():
    """Create a mock httpx AsyncClient."""
    client = MagicMock()
    client.post = AsyncMock()
    client.get = AsyncMock()
    client.aclose = AsyncMock()
    return client


@pytest.fixture
def ollama_client(mock_httpx_client):
    """Create OllamaClient with mocked httpx client."""
    with patch("src.llm.ollama_client.httpx.AsyncClient", return_value=mock_httpx_client):
        client = OllamaClient(
            base_url="http://localhost:11434",
            model="llama3.2:3b",
            timeout=60.0,
        )
        return client


class TestOllamaClientGenerate:
    """Test cases for generate method."""

    @pytest.mark.asyncio
    async def test_generate_success(self, ollama_client, mock_httpx_client):
        """Test successful text generation."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "model": "llama3.2:3b",
            "response": "This is a test response from the LLM.",
            "done": True,
            "prompt_eval_count": 10,
            "eval_count": 15,
            "total_duration": 1000000,
        }
        mock_httpx_client.post.return_value = mock_response

        # Act
        result = await ollama_client.generate(
            prompt="Hello, how are you?",
            temperature=0.7,
        )

        # Assert
        assert isinstance(result, LLMResponse)
        assert result.content == "This is a test response from the LLM."
        assert result.model == "llama3.2:3b"
        assert result.usage["prompt_tokens"] == 10
        assert result.usage["completion_tokens"] == 15
        assert result.usage["total_tokens"] == 25

        # Verify API call
        mock_httpx_client.post.assert_called_once()
        call_args = mock_httpx_client.post.call_args
        assert call_args[0][0] == "/api/generate"
        payload = call_args[1]["json"]
        assert payload["model"] == "llama3.2:3b"
        assert payload["prompt"] == "Hello, how are you?"
        assert payload["options"]["temperature"] == 0.7

    @pytest.mark.asyncio
    async def test_generate_with_system_prompt(self, ollama_client, mock_httpx_client):
        """Test generation with system prompt."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "model": "llama3.2:3b",
            "response": "I am a helpful assistant.",
            "done": True,
            "prompt_eval_count": 20,
            "eval_count": 10,
        }
        mock_httpx_client.post.return_value = mock_response

        # Act
        result = await ollama_client.generate(
            prompt="Who are you?",
            system_prompt="You are a helpful AI assistant.",
        )

        # Assert
        assert result.content == "I am a helpful assistant."

        # Verify system prompt was included
        call_args = mock_httpx_client.post.call_args
        payload = call_args[1]["json"]
        assert payload["system"] == "You are a helpful AI assistant."

    @pytest.mark.asyncio
    async def test_generate_with_max_tokens(self, ollama_client, mock_httpx_client):
        """Test generation with max tokens limit."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "model": "llama3.2:3b",
            "response": "Short response.",
            "done": True,
            "prompt_eval_count": 5,
            "eval_count": 3,
        }
        mock_httpx_client.post.return_value = mock_response

        # Act
        result = await ollama_client.generate(
            prompt="Tell me a story",
            max_tokens=50,
        )

        # Assert
        assert result.content == "Short response."

        # Verify max tokens was set
        call_args = mock_httpx_client.post.call_args
        payload = call_args[1]["json"]
        assert payload["options"]["num_predict"] == 50

    @pytest.mark.asyncio
    async def test_generate_empty_response(self, ollama_client, mock_httpx_client):
        """Test handling of empty response."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "model": "llama3.2:3b",
            "response": "",
            "done": True,
        }
        mock_httpx_client.post.return_value = mock_response

        # Act & Assert
        with pytest.raises(LLMResponseError) as exc_info:
            await ollama_client.generate(prompt="Hello")

        assert "Empty response" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_generate_timeout(self, ollama_client, mock_httpx_client):
        """Test handling of timeout."""
        # Arrange
        mock_httpx_client.post.side_effect = TimeoutException("Request timed out")

        # Act & Assert
        with pytest.raises(LLMTimeoutError) as exc_info:
            await ollama_client.generate(prompt="Hello")

        assert "timed out" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_generate_connection_error(self, ollama_client, mock_httpx_client):
        """Test handling of connection error."""
        # Arrange
        mock_httpx_client.post.side_effect = ConnectError("Connection refused")

        # Act & Assert
        with pytest.raises(LLMConnectionError) as exc_info:
            await ollama_client.generate(prompt="Hello")

        assert "Unable to connect" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_generate_http_error(self, ollama_client, mock_httpx_client):
        """Test handling of HTTP error."""
        # Arrange
        mock_response = MagicMock(spec=Response)
        mock_response.status_code = 500
        mock_response.text = "Internal server error"
        mock_httpx_client.post.side_effect = HTTPStatusError(
            "Server error", request=MagicMock(), response=mock_response
        )

        # Act & Assert
        with pytest.raises(LLMResponseError) as exc_info:
            await ollama_client.generate(prompt="Hello")

        assert "500" in str(exc_info.value)


class TestOllamaClientGenerateWithHistory:
    """Test cases for generate_with_history method."""

    @pytest.mark.asyncio
    async def test_generate_with_history_success(self, ollama_client, mock_httpx_client):
        """Test successful generation with conversation history."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "model": "llama3.2:3b",
            "message": {
                "role": "assistant",
                "content": "I'm doing well, thank you!",
            },
            "done": True,
            "prompt_eval_count": 25,
            "eval_count": 12,
        }
        mock_httpx_client.post.return_value = mock_response

        messages = [
            {"role": "user", "content": "Hello!"},
            {"role": "assistant", "content": "Hi there!"},
            {"role": "user", "content": "How are you?"},
        ]

        # Act
        result = await ollama_client.generate_with_history(
            messages=messages,
            temperature=0.8,
        )

        # Assert
        assert isinstance(result, LLMResponse)
        assert result.content == "I'm doing well, thank you!"
        assert result.usage["prompt_tokens"] == 25
        assert result.usage["completion_tokens"] == 12

        # Verify API call
        mock_httpx_client.post.assert_called_once()
        call_args = mock_httpx_client.post.call_args
        assert call_args[0][0] == "/api/chat"
        payload = call_args[1]["json"]
        assert payload["messages"] == messages
        assert payload["options"]["temperature"] == 0.8

    @pytest.mark.asyncio
    async def test_generate_with_history_empty_response(self, ollama_client, mock_httpx_client):
        """Test handling of empty response in chat."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "model": "llama3.2:3b",
            "message": {
                "role": "assistant",
                "content": "",
            },
            "done": True,
        }
        mock_httpx_client.post.return_value = mock_response

        # Act & Assert
        with pytest.raises(LLMResponseError) as exc_info:
            await ollama_client.generate_with_history(
                messages=[{"role": "user", "content": "Hello"}]
            )

        assert "Empty response" in str(exc_info.value)


class TestOllamaClientHealthCheck:
    """Test cases for health_check method."""

    @pytest.mark.asyncio
    async def test_health_check_success(self, ollama_client, mock_httpx_client):
        """Test successful health check."""
        # Arrange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_httpx_client.get.return_value = mock_response

        # Act
        result = await ollama_client.health_check()

        # Assert
        assert result is True
        mock_httpx_client.get.assert_called_once_with("/api/tags", timeout=5.0)

    @pytest.mark.asyncio
    async def test_health_check_failure(self, ollama_client, mock_httpx_client):
        """Test failed health check."""
        # Arrange
        mock_httpx_client.get.side_effect = Exception("Connection failed")

        # Act
        result = await ollama_client.health_check()

        # Assert
        assert result is False


class TestOllamaClientProperties:
    """Test cases for client properties."""

    def test_model_name_property(self, ollama_client):
        """Test model_name property."""
        assert ollama_client.model_name == "llama3.2:3b"

    def test_provider_property(self, ollama_client):
        """Test provider property."""
        assert ollama_client.provider == "ollama"


class TestOllamaClientContextManager:
    """Test cases for async context manager."""

    @pytest.mark.asyncio
    async def test_context_manager(self, mock_httpx_client):
        """Test async context manager usage."""
        with patch("src.llm.ollama_client.httpx.AsyncClient", return_value=mock_httpx_client):
            async with OllamaClient() as client:
                assert client is not None
                assert isinstance(client, OllamaClient)

            # Verify close was called
            mock_httpx_client.aclose.assert_called_once()

# Made with Bob

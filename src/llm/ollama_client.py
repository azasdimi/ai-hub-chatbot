"""
Ollama LLM client implementation.

This module provides an async client for interacting with Ollama,
a local LLM inference server.
"""

import asyncio
from typing import Any

import httpx

from src.core.config import get_settings
from src.core.exceptions import LLMConnectionError, LLMResponseError, LLMTimeoutError
from src.llm.client import LLMClient, LLMResponse


class OllamaClient(LLMClient):
    """
    Async client for Ollama LLM service.
    
    This client communicates with a local Ollama instance to generate
    text responses using various models (e.g., Llama 3.2 3B).
    """

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ):
        """
        Initialize Ollama client.
        
        Args:
            base_url: Ollama API base URL (defaults to config)
            model: Model name to use (defaults to config)
            timeout: Request timeout in seconds
        """
        settings = get_settings()
        self._base_url = base_url or settings.ollama_url
        self._model = model or settings.ollama_model
        self._timeout = timeout if timeout != 60.0 else float(settings.ollama_timeout)
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(timeout),
        )

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Generate a response from Ollama.
        
        Args:
            prompt: The user prompt/message
            system_prompt: Optional system prompt to set context
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate
            **kwargs: Additional Ollama-specific parameters
            
        Returns:
            LLMResponse with generated content
            
        Raises:
            LLMConnectionError: If unable to connect to Ollama
            LLMTimeoutError: If request times out
            LLMResponseError: If response is invalid
        """
        # Build request payload
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        if system_prompt:
            payload["system"] = system_prompt

        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        # Add any additional options
        if kwargs:
            payload["options"].update(kwargs)

        try:
            # Make request to Ollama
            response = await self._client.post("/api/generate", json=payload)
            response.raise_for_status()
            data = response.json()

            # Extract response content
            content = data.get("response", "")
            if not content:
                raise LLMResponseError(
                    message="Empty response from Ollama",
                    details={"data": data},
                )

            # Build usage statistics
            usage = {
                "prompt_tokens": data.get("prompt_eval_count", 0),
                "completion_tokens": data.get("eval_count", 0),
                "total_tokens": data.get("prompt_eval_count", 0)
                + data.get("eval_count", 0),
            }

            # Build metadata
            metadata = {
                "model": data.get("model", self._model),
                "created_at": data.get("created_at"),
                "done": data.get("done", False),
                "total_duration": data.get("total_duration"),
                "load_duration": data.get("load_duration"),
                "prompt_eval_duration": data.get("prompt_eval_duration"),
                "eval_duration": data.get("eval_duration"),
            }

            return LLMResponse(
                content=content,
                model=self._model,
                usage=usage,
                metadata=metadata,
            )

        except httpx.TimeoutException as e:
            raise LLMTimeoutError(
                message=f"Ollama request timed out after {self._timeout}s",
                details={"timeout": self._timeout},
            ) from e

        except httpx.ConnectError as e:
            raise LLMConnectionError(
                message=f"Unable to connect to Ollama at {self._base_url}",
                details={"base_url": self._base_url},
            ) from e

        except httpx.HTTPStatusError as e:
            raise LLMResponseError(
                message=f"Ollama returned error: {e.response.status_code}",
                details={
                    "status_code": e.response.status_code,
                    "response": e.response.text,
                },
            ) from e

        except Exception as e:
            raise LLMResponseError(
                message=f"Unexpected error from Ollama: {str(e)}",
                details={"error_type": type(e).__name__},
            ) from e

    async def generate_with_history(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Generate a response with conversation history.
        
        Ollama's /api/chat endpoint supports conversation history.
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate
            **kwargs: Additional Ollama-specific parameters
            
        Returns:
            LLMResponse with generated content
            
        Raises:
            LLMConnectionError: If unable to connect to Ollama
            LLMTimeoutError: If request times out
            LLMResponseError: If response is invalid
        """
        # Build request payload
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        # Add any additional options
        if kwargs:
            payload["options"].update(kwargs)

        try:
            # Make request to Ollama chat endpoint
            response = await self._client.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()

            # Extract response content
            message = data.get("message", {})
            content = message.get("content", "")

            if not content:
                raise LLMResponseError(
                    message="Empty response from Ollama",
                    details={"data": data},
                )

            # Build usage statistics
            usage = {
                "prompt_tokens": data.get("prompt_eval_count", 0),
                "completion_tokens": data.get("eval_count", 0),
                "total_tokens": data.get("prompt_eval_count", 0)
                + data.get("eval_count", 0),
            }

            # Build metadata
            metadata = {
                "model": data.get("model", self._model),
                "created_at": data.get("created_at"),
                "done": data.get("done", False),
                "total_duration": data.get("total_duration"),
                "load_duration": data.get("load_duration"),
                "prompt_eval_duration": data.get("prompt_eval_duration"),
                "eval_duration": data.get("eval_duration"),
            }

            return LLMResponse(
                content=content,
                model=self._model,
                usage=usage,
                metadata=metadata,
            )

        except httpx.TimeoutException as e:
            raise LLMTimeoutError(
                message=f"Ollama request timed out after {self._timeout}s",
                details={"timeout": self._timeout},
            ) from e

        except httpx.ConnectError as e:
            raise LLMConnectionError(
                message=f"Unable to connect to Ollama at {self._base_url}",
                details={"base_url": self._base_url},
            ) from e

        except httpx.HTTPStatusError as e:
            raise LLMResponseError(
                message=f"Ollama returned error: {e.response.status_code}",
                details={
                    "status_code": e.response.status_code,
                    "response": e.response.text,
                },
            ) from e

        except Exception as e:
            raise LLMResponseError(
                message=f"Unexpected error from Ollama: {str(e)}",
                details={"error_type": type(e).__name__},
            ) from e

    async def health_check(self) -> bool:
        """
        Check if Ollama service is available.
        
        Returns:
            True if service is healthy, False otherwise
        """
        try:
            response = await self._client.get("/api/tags", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False

    @property
    def model_name(self) -> str:
        """Get the name of the model being used."""
        return self._model

    @property
    def provider(self) -> str:
        """Get the name of the LLM provider."""
        return "ollama"

    async def close(self) -> None:
        """Close the HTTP client connection."""
        await self._client.aclose()

    async def __aenter__(self) -> "OllamaClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()

# Made with Bob

"""
LLM client abstraction layer.

This module defines the abstract base class for LLM clients, allowing
easy swapping of different LLM providers (Ollama, OpenAI, Anthropic, etc.)
using the Strategy pattern.
"""

from abc import ABC, abstractmethod
from typing import Any


class LLMResponse:
    """
    Standardized response from LLM clients.
    
    This class provides a consistent interface for LLM responses
    regardless of the underlying provider.
    """

    def __init__(
        self,
        content: str,
        model: str,
        usage: dict[str, int] | None = None,
        metadata: dict[str, Any] | None = None,
    ):
        """
        Initialize LLM response.
        
        Args:
            content: The generated text response
            model: Name of the model used
            usage: Token usage statistics (prompt_tokens, completion_tokens, total_tokens)
            metadata: Additional provider-specific metadata
        """
        self.content = content
        self.model = model
        self.usage = usage or {}
        self.metadata = metadata or {}

    def __str__(self) -> str:
        """String representation of the response."""
        return self.content

    def __repr__(self) -> str:
        """Developer-friendly representation."""
        return f"LLMResponse(model={self.model}, content_length={len(self.content)})"


class LLMClient(ABC):
    """
    Abstract base class for LLM clients.
    
    This class defines the interface that all LLM client implementations
    must follow, enabling the Strategy pattern for easy provider swapping.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Generate a response from the LLM.
        
        Args:
            prompt: The user prompt/message
            system_prompt: Optional system prompt to set context
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate
            **kwargs: Provider-specific parameters
            
        Returns:
            LLMResponse with generated content
            
        Raises:
            LLMError: If generation fails
        """
        pass

    @abstractmethod
    async def generate_with_history(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Generate a response with conversation history.
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys
                     Example: [{"role": "user", "content": "Hello"}]
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate
            **kwargs: Provider-specific parameters
            
        Returns:
            LLMResponse with generated content
            
        Raises:
            LLMError: If generation fails
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the LLM service is available.
        
        Returns:
            True if service is healthy, False otherwise
        """
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """
        Get the name of the model being used.
        
        Returns:
            Model name string
        """
        pass

    @property
    @abstractmethod
    def provider(self) -> str:
        """
        Get the name of the LLM provider.
        
        Returns:
            Provider name (e.g., "ollama", "openai", "anthropic")
        """
        pass

# Made with Bob

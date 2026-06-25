"""
Custom exceptions for the application.

This module defines custom exceptions used throughout the application.
Specific exception classes are added as features are implemented (YAGNI principle).
"""


class AppException(Exception):
    """
    Base exception for all application errors.
    
    All custom exceptions should inherit from this class to allow
    for centralized error handling and logging.
    """

    def __init__(self, message: str, details: dict | None = None) -> None:
        """
        Initialize application exception.

        Args:
            message: Human-readable error message
            details: Optional dictionary with additional error context
        """
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        """String representation of the exception."""
        if self.details:
            return f"{self.message} | Details: {self.details}"
        return self.message


# Specific exceptions will be added here as features are implemented
# Examples:
# - SessionNotFoundError (when implementing session management)
# - LLMError (when implementing LLM integration)
# - DuplicateDetectionError (when implementing duplicate detection)

# Made with Bob

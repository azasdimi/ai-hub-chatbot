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


# LLM-related exceptions


class LLMError(AppException):
    """Base exception for LLM-related errors."""

    pass


class LLMConnectionError(LLMError):
    """Raised when unable to connect to LLM service."""

    pass


class LLMTimeoutError(LLMError):
    """Raised when LLM request times out."""

    pass


class LLMResponseError(LLMError):
    """Raised when LLM returns an invalid or unexpected response."""

    pass


# Session-related exceptions


class SessionError(AppException):
    """Base exception for session-related errors."""

    pass


class SessionNotFoundError(SessionError):
    """Raised when a session cannot be found."""

    pass


class SessionExpiredError(SessionError):
    """Raised when attempting to use an expired session."""

    pass


class SessionCompletedError(SessionError):
    """Raised when attempting to modify a completed session."""

    pass


# Data validation exceptions


class ValidationError(AppException):
    """Base exception for validation errors."""

    pass


class InvalidInputError(ValidationError):
    """Raised when user input fails validation."""

    pass


class MissingRequiredFieldError(ValidationError):
    """Raised when a required field is missing."""

    pass


# Duplicate detection exceptions


class DuplicateDetectionError(AppException):
    """Raised when duplicate detection fails."""

    pass


# Request persistence exceptions


class RequestPersistenceError(AppException):
    """Raised when request persistence fails."""

    pass

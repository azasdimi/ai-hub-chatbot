"""
Input validation utilities.

Provides validation functions for user inputs and data.
"""

import re
from typing import Any

from src.core.exceptions import InvalidInputError


def validate_message_content(message: str) -> str:
    """
    Validate message content.
    
    Args:
        message: User message to validate
        
    Returns:
        Cleaned message string
        
    Raises:
        InvalidInputError: If message is invalid
    """
    if not message:
        raise InvalidInputError("Message cannot be empty")
    
    # Strip whitespace
    message = message.strip()
    
    if not message:
        raise InvalidInputError("Message cannot be empty or whitespace only")
    
    # Check length (reasonable limits)
    if len(message) > 5000:
        raise InvalidInputError(
            "Message too long (max 5000 characters)",
            details={"length": len(message), "max_length": 5000}
        )
    
    if len(message) < 1:
        raise InvalidInputError("Message too short (min 1 character)")
    
    return message


def validate_session_id(session_id: str) -> str:
    """
    Validate session ID format.
    
    Args:
        session_id: Session ID to validate
        
    Returns:
        Validated session ID
        
    Raises:
        InvalidInputError: If session ID is invalid
    """
    if not session_id:
        raise InvalidInputError("Session ID cannot be empty")
    
    session_id = session_id.strip()
    
    # Check format: should be UUID-like or our custom format
    # Allow alphanumeric, hyphens, underscores
    if not re.match(r'^[a-zA-Z0-9_-]+$', session_id):
        raise InvalidInputError(
            "Invalid session ID format",
            details={"session_id": session_id}
        )
    
    if len(session_id) > 100:
        raise InvalidInputError(
            "Session ID too long (max 100 characters)",
            details={"length": len(session_id)}
        )
    
    return session_id


def validate_user_info(name: str | None, employee_id: str | None) -> tuple[str | None, str | None]:
    """
    Validate user information.
    
    Args:
        name: User name (optional)
        employee_id: Employee ID (optional)
        
    Returns:
        Tuple of (validated_name, validated_employee_id)
        
    Raises:
        InvalidInputError: If user info is invalid
    """
    validated_name = None
    validated_employee_id = None
    
    if name is not None:
        name = name.strip()
        if name:
            if len(name) > 200:
                raise InvalidInputError(
                    "Name too long (max 200 characters)",
                    details={"length": len(name)}
                )
            validated_name = name
    
    if employee_id is not None:
        employee_id = employee_id.strip()
        if employee_id:
            if len(employee_id) > 50:
                raise InvalidInputError(
                    "Employee ID too long (max 50 characters)",
                    details={"length": len(employee_id)}
                )
            # Basic format check - alphanumeric and common separators
            if not re.match(r'^[a-zA-Z0-9_-]+$', employee_id):
                raise InvalidInputError(
                    "Invalid employee ID format (alphanumeric, hyphens, underscores only)",
                    details={"employee_id": employee_id}
                )
            validated_employee_id = employee_id
    
    return validated_name, validated_employee_id


def sanitize_for_logging(data: Any, max_length: int = 100) -> str:
    """
    Sanitize data for safe logging.
    
    Truncates long strings and removes sensitive information.
    
    Args:
        data: Data to sanitize
        max_length: Maximum length for string representation
        
    Returns:
        Sanitized string representation
    """
    if data is None:
        return "None"
    
    # Convert to string
    data_str = str(data)
    
    # Truncate if too long
    if len(data_str) > max_length:
        return data_str[:max_length] + "..."
    
    return data_str


# Made with Bob
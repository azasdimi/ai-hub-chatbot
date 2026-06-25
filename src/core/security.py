"""
Security utilities for the application.

This module handles security-related operations such as hashing user identities
for privacy-preserving duplicate detection.
"""

import hashlib

from src.core.config import get_settings


def create_user_hash(name: str, employee_id: str) -> str:
    """
    Create a deterministic hash for user identity.
    
    This function creates a privacy-preserving hash of the user's name and
    employee ID. The hash is used for duplicate detection without exposing
    PII in database queries or logs.
    
    Note: Since name is user-entered, it's subject to typos/variations.
    In production, name and employee_id would come from SSO/identity service,
    eliminating this issue. For this demo, we normalize name to handle common
    variations (case, whitespace).
    
    Args:
        name: User's full name (will be normalized)
        employee_id: User's employee ID (will be normalized)
        
    Returns:
        SHA-256 hash string (64 characters)
        
    Example:
        >>> create_user_hash("John Smith", "EMP12345")
        'a1b2c3d4...'  # 64-character hash
    """
    settings = get_settings()
    
    # Normalize name to handle common typos/variations
    # - Convert to lowercase (handles "John" vs "john")
    # - Strip whitespace (handles " John Smith " vs "John Smith")
    # - Remove internal spaces (handles "JohnSmith" vs "John Smith")
    normalized_name = name.lower().strip().replace(" ", "")
    
    # Normalize employee ID (typically more consistent, but just in case)
    # - Strip whitespace
    # - Convert to uppercase (handles "emp12345" vs "EMP12345")
    normalized_id = employee_id.strip().upper()
    
    # Combine with salt for additional security
    combined = f"{normalized_name}:{normalized_id}:{settings.hash_salt}"
    
    # Create SHA-256 hash
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def validate_hash(hash_value: str) -> bool:
    """
    Validate that a string is a valid SHA-256 hash.
    
    Args:
        hash_value: String to validate
        
    Returns:
        True if valid SHA-256 hash format, False otherwise
    """
    if not isinstance(hash_value, str):
        return False
    
    # SHA-256 produces 64 hexadecimal characters
    if len(hash_value) != 64:
        return False
    
    # Check if all characters are valid hexadecimal
    try:
        int(hash_value, 16)
        return True
    except ValueError:
        return False

# Made with Bob

"""
Logging configuration for the application.

This module sets up structured logging with appropriate formatting
and log levels based on the application environment.
"""

import logging
import sys
from typing import Any

from src.core.config import get_settings


def setup_logging() -> None:
    """
    Configure application logging.
    
    Sets up logging with:
    - Appropriate log level from settings
    - Structured format with timestamp, level, and message
    - Output to stdout for Docker compatibility
    """
    settings = get_settings()
    
    # Create formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level)
    
    # Remove existing handlers
    root_logger.handlers.clear()
    
    # Add stdout handler (Docker-friendly)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Reduce noise from third-party libraries
    logging.getLogger("motor").setLevel(logging.WARNING)
    logging.getLogger("pymongo").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a module.
    
    Args:
        name: Logger name (typically __name__ of the module)
        
    Returns:
        Configured logger instance
        
    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("Processing request")
    """
    return logging.getLogger(name)


def log_exception(logger: logging.Logger, exc: Exception, context: dict[str, Any] | None = None) -> None:
    """
    Log an exception with context.
    
    Args:
        logger: Logger instance
        exc: Exception to log
        context: Optional context dictionary
    """
    context_str = f" | Context: {context}" if context else ""
    logger.error(f"{exc.__class__.__name__}: {str(exc)}{context_str}", exc_info=True)

# Made with Bob

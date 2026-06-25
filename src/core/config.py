"""
Application configuration management using Pydantic Settings.

This module handles all configuration loading from environment variables
and provides type-safe access to application settings.
"""

from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_env: str = Field(default="development", description="Application environment")
    log_level: str = Field(default="INFO", description="Logging level")

    # API Configuration
    api_v1_prefix: str = Field(default="/api/v1", description="API v1 prefix")
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="CORS allowed origins",
    )

    # MongoDB Configuration
    mongodb_url: str = Field(
        default="mongodb://localhost:27017",
        description="MongoDB connection URL",
    )
    mongodb_db_name: str = Field(
        default="ai_hub_chatbot",
        description="MongoDB database name",
    )

    # Ollama Configuration
    ollama_url: str = Field(
        default="http://localhost:11434",
        description="Ollama API URL",
    )
    ollama_model: str = Field(
        default="llama3.2:3b",
        description="Ollama model to use",
    )
    ollama_timeout: int = Field(
        default=120,
        description="Ollama request timeout in seconds",
    )

    # Security
    hash_salt: str = Field(
        default="change-this-in-production",
        description="Salt for hashing user identities",
    )

    # Session Configuration
    session_ttl_minutes: int = Field(
        default=30,
        description="Session time-to-live in minutes",
    )

    # Prompt Configuration
    prompts_file: str = Field(
        default="config/prompts.yaml",
        description="Path to prompts configuration file",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        """Parse CORS origins from string or list."""
        if isinstance(v, str):
            # Handle JSON string format from environment variable
            import json

            try:
                return json.loads(v)
            except json.JSONDecodeError:
                # Fallback to comma-separated string
                return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is valid."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"log_level must be one of {valid_levels}")
        return v_upper

    @field_validator("session_ttl_minutes")
    @classmethod
    def validate_session_ttl(cls, v: int) -> int:
        """Validate session TTL is positive."""
        if v <= 0:
            raise ValueError("session_ttl_minutes must be positive")
        return v

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.app_env.lower() == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_env.lower() == "production"

    @property
    def session_ttl_seconds(self) -> int:
        """Get session TTL in seconds."""
        return self.session_ttl_minutes * 60


@lru_cache
def get_settings() -> Settings:
    """
    Get cached application settings.

    This function is cached to avoid re-reading environment variables
    on every call. Use this function throughout the application to
    access settings.

    Returns:
        Settings: Application settings instance
    """
    return Settings()


# Convenience function for FastAPI dependency injection
def get_settings_dependency() -> Settings:
    """
    FastAPI dependency for injecting settings.

    Usage:
        @app.get("/")
        async def root(settings: Settings = Depends(get_settings_dependency)):
            return {"env": settings.app_env}
    """
    return get_settings()

# Made with Bob

"""
Health check endpoint for monitoring application status.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.core.config import Settings, get_settings_dependency

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str
    environment: str
    version: str = "0.1.0"


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings_dependency)) -> HealthResponse:
    """
    Health check endpoint.

    Returns basic application status and configuration info.
    Useful for monitoring and load balancer health checks.

    Returns:
        HealthResponse: Application health status
    """
    return HealthResponse(
        status="healthy",
        environment=settings.app_env,
    )

# Made with Bob

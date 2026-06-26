"""
FastAPI application entry point.

This module initializes the FastAPI application with all routes,
middleware, and configuration.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import chat, health
from src.core.config import get_settings
from src.utils.logging import get_logger, setup_logging

# Setup logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.
    
    Handles startup and shutdown events for the application.
    """
    # Startup
    settings = get_settings()
    logger.info(f"Starting application in {settings.app_env} mode")
    logger.info(f"API available at {settings.api_v1_prefix}")
    
    # Connect to database
    from src.data.database import DatabaseManager
    await DatabaseManager.connect()
    
    yield
    
    # Shutdown
    logger.info("Shutting down application")
    await DatabaseManager.disconnect()


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    
    Returns:
        FastAPI: Configured application instance
    """
    settings = get_settings()
    
    app = FastAPI(
        title="AI Hub Engineering Request Chatbot",
        description="LLM-powered conversational REST API for collecting engineering requests",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    
    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Include routers
    app.include_router(health.router)
    app.include_router(chat.router)
    
    # TODO: Add more routers as they are implemented
    # app.include_router(chat.router, prefix=settings.api_v1_prefix)
    
    return app


# Create application instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    settings = get_settings()
    
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )

# Made with Bob

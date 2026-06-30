"""
E2E Test Configuration

This module provides fixtures for end-to-end testing using async client.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.main import app
from src.data.database import DatabaseManager


@pytest_asyncio.fixture
async def client():
    """
    Create an async HTTP client for E2E testing.
    
    This uses httpx.AsyncClient which properly handles async operations.
    Each test gets its own database connection in the same event loop.
    
    Yields:
        AsyncClient: Async HTTP client for testing
    """
    # Connect to database in the current event loop
    await DatabaseManager.connect()
    
    try:
        # Create async client with ASGI transport
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver"
        ) as ac:
            yield ac
    finally:
        # Disconnect from database
        await DatabaseManager.disconnect()

# Made with Bob

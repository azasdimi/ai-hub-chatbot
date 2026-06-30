"""Unit tests for chat API routes."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes.chat import router
from src.data.models.session import Message, SessionDocument, SessionState


@pytest.fixture
def mock_repo():
    """Create a mock repository."""
    repo = MagicMock()
    repo.create = AsyncMock()
    repo.get_by_id = AsyncMock()
    repo.update = AsyncMock()
    repo.delete = AsyncMock()
    return repo


@pytest.fixture
def mock_persistence_service():
    """Create a mock request persistence service."""
    service = MagicMock()
    service.save_completed_request = AsyncMock()
    return service


@pytest.fixture
def mock_request_repo():
    """Create a mock request repository."""
    repo = MagicMock()
    repo.create = AsyncMock()
    repo.get_by_id = AsyncMock()
    repo.update = AsyncMock()
    return repo


@pytest.fixture
def mock_conversation_service():
    """Create a mock conversation service."""
    service = MagicMock()
    service.process_message = AsyncMock(return_value=("Test response", {"test": "data"}))
    return service


@pytest.fixture
def app(mock_repo, mock_request_repo, mock_persistence_service, mock_conversation_service):
    """Create a FastAPI app with chat routes and mocked dependencies."""
    from src.api.routes.chat import (
        get_session_repository,
        get_request_repository,
        get_request_persistence_service,
        get_conversation_service,
    )
    
    app = FastAPI()
    app.include_router(router)
    
    # Override all dependencies that require database
    app.dependency_overrides[get_session_repository] = lambda: mock_repo
    app.dependency_overrides[get_request_repository] = lambda: mock_request_repo
    app.dependency_overrides[get_request_persistence_service] = lambda: mock_persistence_service
    app.dependency_overrides[get_conversation_service] = lambda: mock_conversation_service
    
    return app


@pytest.fixture
def client(app):
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_session():
    """Create a mock session document."""
    return SessionDocument(
        session_id="test-session-123",
        user_hash=None,
        state=SessionState.ACTIVE,
        collected_data={},
        conversation_history=[],
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )


class TestStartChatEndpoint:
    """Test cases for POST /chat/start endpoint."""

    @pytest.mark.asyncio
    async def test_start_chat_without_user_info(self, client, mock_repo):
        """Test starting a chat without providing user information."""
        with patch("src.api.routes.chat.uuid4") as mock_uuid:
            # Setup mocks
            mock_uuid.return_value = MagicMock(hex="test-session-123")
            
            # Make request
            response = client.post("/chat/start", json={})
            
            # Assert
            assert response.status_code == 200
            data = response.json()
            assert "session_id" in data
            assert "message" in data
            assert "expires_at" in data
            assert "Hello" in data["message"] or "welcome" in data["message"].lower()
            
            # Verify repository was called
            mock_repo.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_start_chat_with_user_info(self, client, mock_repo):
        """Test starting a chat with user name and employee ID."""
        with patch("src.api.routes.chat.create_user_hash") as mock_hash, \
             patch("src.api.routes.chat.uuid4") as mock_uuid:
            
            # Setup mocks
            mock_uuid.return_value = MagicMock(hex="test-session-456")
            mock_hash.return_value = "hash-abc123"
            
            # Make request
            response = client.post(
                "/chat/start",
                json={
                    "user_name": "John Doe",
                    "employee_id": "EMP001"
                }
            )
            
            # Assert
            assert response.status_code == 200
            data = response.json()
            assert "session_id" in data
            assert "message" in data
            # Should personalize greeting with name
            assert "John" in data["message"] or "john" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_start_chat_creates_session(self, client, mock_repo):
        """Test that starting a chat creates a session in the database."""
        with patch("src.api.routes.chat.uuid4") as mock_uuid:
            
            # Setup mocks
            mock_uuid.return_value = MagicMock(hex="test-session-789")
            
            # Make request
            response = client.post("/chat/start", json={})
            
            # Assert repository was called
            assert response.status_code == 200
            mock_repo.create.assert_called_once()
            
            # Verify session document structure
            call_args = mock_repo.create.call_args[0][0]
            assert call_args.session_id == "test-session-789"
            assert call_args.state == SessionState.ACTIVE
            assert len(call_args.conversation_history) == 1  # Initial greeting
            assert call_args.conversation_history[0].role == "assistant"


class TestSendMessageEndpoint:
    """Test cases for POST /chat/message endpoint."""

    @pytest.mark.asyncio
    async def test_send_message_success(self, client, mock_repo, mock_session):
        """Test sending a message to an active session."""
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=mock_session)
        mock_repo.update = AsyncMock(return_value=True)
        
        # Make request
        response = client.post(
            "/chat/message",
            json={
                "session_id": "test-session-123",
                "message": "I need database access"
            }
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"
        assert data["user_message"] == "I need database access"
        assert "assistant_message" in data
        assert "session_state" in data
        assert "collected_data" in data

    @pytest.mark.asyncio
    async def test_send_message_session_not_found(self, client, mock_repo):
        """Test sending a message to a non-existent session."""
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=None)
        
        # Make request
        response = client.post(
            "/chat/message",
            json={
                "session_id": "non-existent",
                "message": "Hello"
            }
        )
        
        # Assert
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_send_message_to_expired_session(self, client, mock_repo):
        """Test sending a message to an expired session."""
        expired_session = SessionDocument(
            session_id="expired-session",
            user_hash=None,
            state=SessionState.EXPIRED,
            collected_data={},
            conversation_history=[],
            created_at=datetime.now(timezone.utc) - timedelta(hours=1),
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=30),
        )
        
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=expired_session)
        
        # Make request
        response = client.post(
            "/chat/message",
            json={
                "session_id": "expired-session",
                "message": "Hello"
            }
        )
        
        # Assert
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_send_message_to_completed_session(self, client, mock_repo):
        """Test sending a message to a completed session."""
        completed_session = SessionDocument(
            session_id="completed-session",
            user_hash="hash-123",
            state=SessionState.COMPLETED,
            collected_data={"request_type": "database_access"},
            conversation_history=[],
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=completed_session)
        
        # Make request
        response = client.post(
            "/chat/message",
            json={
                "session_id": "completed-session",
                "message": "Hello"
            }
        )
        
        # Assert
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_send_empty_message(self, client):
        """Test sending an empty message."""
        response = client.post(
            "/chat/message",
            json={
                "session_id": "test-session",
                "message": ""
            }
        )
        
        # Assert validation error
        assert response.status_code == 422  # Unprocessable Entity

    @pytest.mark.asyncio
    async def test_send_message_updates_conversation_history(self, client, mock_repo, mock_session):
        """Test that sending a message updates the conversation history."""
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=mock_session)
        mock_repo.update = AsyncMock(return_value=True)
        
        # Make request
        response = client.post(
            "/chat/message",
            json={
                "session_id": "test-session-123",
                "message": "I need production access"
            }
        )
        
        # Assert
        assert response.status_code == 200
        
        # Verify update was called
        mock_repo.update.assert_called_once()
        updated_session = mock_repo.update.call_args[0][0]
        
        # Should have user message and assistant response
        assert len(updated_session.conversation_history) >= 2
        assert updated_session.conversation_history[-2].role == "user"
        assert updated_session.conversation_history[-2].content == "I need production access"
        assert updated_session.conversation_history[-1].role == "assistant"

    @pytest.mark.asyncio
    async def test_send_message_collects_data(self, client, mock_repo, mock_session):
        """Test that sending a message can collect data."""
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=mock_session)
        mock_repo.update = AsyncMock(return_value=True)
        
        # Make request with information
        response = client.post(
            "/chat/message",
            json={
                "session_id": "test-session-123",
                "message": "I need database access for production environment"
            }
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        
        # Should start collecting data
        assert "collected_data" in data
        # Data collection happens in conversation service (tested separately)


class TestGetSessionEndpoint:
    """Test cases for GET /chat/{session_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_session_success(self, client, mock_repo, mock_session):
        """Test retrieving an existing session."""
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=mock_session)
        
        # Make request
        response = client.get("/chat/test-session-123")
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"
        assert data["state"] == "active"
        assert "collected_data" in data
        assert "conversation_history" in data
        assert "created_at" in data
        assert "expires_at" in data

    @pytest.mark.asyncio
    async def test_get_session_not_found(self, client, mock_repo):
        """Test retrieving a non-existent session."""
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=None)
        
        # Make request
        response = client.get("/chat/non-existent")
        
        # Assert
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_get_session_with_conversation_history(self, client, mock_repo):
        """Test retrieving a session with conversation history."""
        session_with_history = SessionDocument(
            session_id="session-with-history",
            user_hash="hash-123",
            state=SessionState.ACTIVE,
            collected_data={"request_type": "database_access"},
            conversation_history=[
                Message(role="assistant", content="Hello!", timestamp=datetime.now(timezone.utc)),
                Message(role="user", content="I need access", timestamp=datetime.now(timezone.utc)),
                Message(role="assistant", content="What type?", timestamp=datetime.now(timezone.utc)),
            ],
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        
        # Setup mocks
        mock_repo.get_by_id = AsyncMock(return_value=session_with_history)
        
        # Make request
        response = client.get("/chat/session-with-history")
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data["conversation_history"]) == 3
        assert data["conversation_history"][0]["role"] == "assistant"
        assert data["conversation_history"][1]["role"] == "user"


class TestDeleteSessionEndpoint:
    """Test cases for DELETE /chat/{session_id} endpoint."""

    @pytest.mark.asyncio
    async def test_delete_session_success(self, client, mock_repo):
        """Test successfully deleting a session."""
        # Setup mocks
        mock_repo.delete = AsyncMock(return_value=True)
        
        # Make request
        response = client.delete("/chat/test-session-123")
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"
        assert "message" in data
        assert "deleted" in data["message"].lower()
        
        # Verify repository was called
        mock_repo.delete.assert_called_once_with("test-session-123")

    @pytest.mark.asyncio
    async def test_delete_session_not_found(self, client, mock_repo):
        """Test deleting a non-existent session."""
        # Setup mocks
        mock_repo.delete = AsyncMock(return_value=False)
        
        # Make request
        response = client.delete("/chat/non-existent")
        
        # Assert
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_delete_session_cleanup(self, client, mock_repo):
        """Test that delete actually removes the session."""
        # Setup mocks
        mock_repo.delete = AsyncMock(return_value=True)
        
        # Make request
        response = client.delete("/chat/cleanup-test")
        
        # Assert
        assert response.status_code == 200
        
        # Verify delete was called with correct ID
        mock_repo.delete.assert_called_once_with("cleanup-test")

# Made with Bob

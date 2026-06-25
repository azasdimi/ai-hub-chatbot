"""
Unit tests for SessionRepository using TDD approach.

These tests use mocked database to test business logic without
requiring a real MongoDB instance.
"""

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.data.models.session import SessionDocument, SessionState
from src.data.repositories.session_repository import SessionRepository


@pytest.fixture
def mock_database() -> AsyncMock:
    """Create a mocked MongoDB database."""
    db = AsyncMock()
    db.sessions = AsyncMock()
    return db


@pytest.fixture
def session_repository(mock_database: AsyncMock) -> SessionRepository:
    """Create SessionRepository with mocked database."""
    return SessionRepository(mock_database)


@pytest.fixture
def sample_session() -> SessionDocument:
    """Create a sample session document."""
    return SessionDocument(
        session_id=str(uuid.uuid4()),
        state=SessionState.ACTIVE,
        collected_data={},
        conversation_history=[],
    )


class TestSessionRepositoryCreate:
    """Tests for creating sessions."""

    @pytest.mark.asyncio
    async def test_create_session_success(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
        sample_session: SessionDocument,
    ) -> None:
        """Test successful session creation."""
        # Arrange
        mock_database.sessions.insert_one.return_value = AsyncMock(
            inserted_id="mock_id"
        )

        # Act
        result = await session_repository.create(sample_session)

        # Assert
        assert result == sample_session
        mock_database.sessions.insert_one.assert_called_once()
        call_args = mock_database.sessions.insert_one.call_args[0][0]
        assert call_args["session_id"] == sample_session.session_id
        assert call_args["state"] == SessionState.ACTIVE.value

    @pytest.mark.asyncio
    async def test_create_session_with_user_hash(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
    ) -> None:
        """Test session creation with user hash."""
        # Arrange
        session = SessionDocument(
            session_id=str(uuid.uuid4()),
            user_hash="test_hash_123",
            state=SessionState.ACTIVE,
        )
        mock_database.sessions.insert_one.return_value = AsyncMock(
            inserted_id="mock_id"
        )

        # Act
        result = await session_repository.create(session)

        # Assert
        assert result.user_hash == "test_hash_123"
        mock_database.sessions.insert_one.assert_called_once()


class TestSessionRepositoryGet:
    """Tests for retrieving sessions."""

    @pytest.mark.asyncio
    async def test_get_session_by_id_found(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
        sample_session: SessionDocument,
    ) -> None:
        """Test retrieving an existing session."""
        # Arrange
        mock_database.sessions.find_one.return_value = sample_session.to_mongo()

        # Act
        result = await session_repository.get_by_id(sample_session.session_id)

        # Assert
        assert result is not None
        assert result.session_id == sample_session.session_id
        mock_database.sessions.find_one.assert_called_once_with(
            {"session_id": sample_session.session_id}
        )

    @pytest.mark.asyncio
    async def test_get_session_by_id_not_found(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
    ) -> None:
        """Test retrieving a non-existent session."""
        # Arrange
        mock_database.sessions.find_one.return_value = None

        # Act
        result = await session_repository.get_by_id("non_existent_id")

        # Assert
        assert result is None
        mock_database.sessions.find_one.assert_called_once()


class TestSessionRepositoryUpdate:
    """Tests for updating sessions."""

    @pytest.mark.asyncio
    async def test_update_session_success(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
        sample_session: SessionDocument,
    ) -> None:
        """Test successful session update."""
        # Arrange
        sample_session.collected_data["name"] = "John Doe"
        mock_database.sessions.update_one.return_value = AsyncMock(
            matched_count=1,
            modified_count=1,
        )

        # Act
        result = await session_repository.update(sample_session)

        # Assert
        assert result is True
        mock_database.sessions.update_one.assert_called_once()
        call_args = mock_database.sessions.update_one.call_args
        assert call_args[0][0] == {"session_id": sample_session.session_id}
        assert "collected_data" in call_args[0][1]["$set"]

    @pytest.mark.asyncio
    async def test_update_session_not_found(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
        sample_session: SessionDocument,
    ) -> None:
        """Test updating a non-existent session."""
        # Arrange
        mock_database.sessions.update_one.return_value = AsyncMock(
            matched_count=0,
            modified_count=0,
        )

        # Act
        result = await session_repository.update(sample_session)

        # Assert
        assert result is False
        mock_database.sessions.update_one.assert_called_once()


class TestSessionRepositoryDelete:
    """Tests for deleting sessions."""

    @pytest.mark.asyncio
    async def test_delete_session_success(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
    ) -> None:
        """Test successful session deletion."""
        # Arrange
        session_id = str(uuid.uuid4())
        mock_database.sessions.delete_one.return_value = AsyncMock(
            deleted_count=1
        )

        # Act
        result = await session_repository.delete(session_id)

        # Assert
        assert result is True
        mock_database.sessions.delete_one.assert_called_once_with(
            {"session_id": session_id}
        )

    @pytest.mark.asyncio
    async def test_delete_session_not_found(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
    ) -> None:
        """Test deleting a non-existent session."""
        # Arrange
        mock_database.sessions.delete_one.return_value = AsyncMock(
            deleted_count=0
        )

        # Act
        result = await session_repository.delete("non_existent_id")

        # Assert
        assert result is False
        mock_database.sessions.delete_one.assert_called_once()


class TestSessionRepositoryQuery:
    """Tests for querying sessions."""

    @pytest.mark.asyncio
    async def test_get_active_sessions(
        self,
        session_repository: SessionRepository,
        mock_database: AsyncMock,
    ) -> None:
        """Test retrieving active sessions."""
        # Arrange
        sample_doc = SessionDocument(
            session_id=str(uuid.uuid4()),
            state=SessionState.ACTIVE,
        ).to_mongo()
        
        # Create a proper mock cursor that handles the async chain
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[sample_doc])
        
        # Mock find() to return a MagicMock that has limit()
        mock_find_result = MagicMock()
        mock_find_result.limit = MagicMock(return_value=mock_cursor)
        mock_database.sessions.find = MagicMock(return_value=mock_find_result)

        # Act
        result = await session_repository.get_active_sessions()

        # Assert
        assert len(result) == 1
        assert result[0].state == SessionState.ACTIVE
        mock_database.sessions.find.assert_called_once_with(
            {"state": SessionState.ACTIVE.value}
        )
        mock_find_result.limit.assert_called_once_with(100)

# Made with Bob

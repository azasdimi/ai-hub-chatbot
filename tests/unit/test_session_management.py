"""
Unit tests for session management features.

Tests cleanup methods, state transitions, and TTL management.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.data.models.session import SessionDocument, SessionState
from src.data.repositories.session_repository import SessionRepository


@pytest.fixture
def mock_collection():
    """Create a mock MongoDB collection."""
    collection = MagicMock()
    collection.delete_many = AsyncMock()
    collection.update_one = AsyncMock()
    collection.aggregate = MagicMock()
    return collection


@pytest.fixture
def repository(mock_collection):
    """Create a SessionRepository with mocked collection."""
    mock_db = MagicMock()
    mock_db.sessions = mock_collection
    return SessionRepository(mock_db)


class TestCleanupExpiredSessions:
    """Test cleanup of expired sessions."""
    
    @pytest.mark.asyncio
    async def test_cleanup_expired_sessions_success(self, repository, mock_collection):
        """Test successful cleanup of expired sessions."""
        # Arrange
        mock_collection.delete_many.return_value = MagicMock(deleted_count=5)
        
        # Act
        deleted_count = await repository.cleanup_expired_sessions()
        
        # Assert
        assert deleted_count == 5
        mock_collection.delete_many.assert_called_once()
        call_args = mock_collection.delete_many.call_args[0][0]
        assert "expires_at" in call_args
        assert "$lt" in call_args["expires_at"]
    
    @pytest.mark.asyncio
    async def test_cleanup_no_expired_sessions(self, repository, mock_collection):
        """Test cleanup when no sessions are expired."""
        # Arrange
        mock_collection.delete_many.return_value = MagicMock(deleted_count=0)
        
        # Act
        deleted_count = await repository.cleanup_expired_sessions()
        
        # Assert
        assert deleted_count == 0


class TestCleanupOldCompletedSessions:
    """Test cleanup of old completed sessions."""
    
    @pytest.mark.asyncio
    async def test_cleanup_old_completed_default_days(self, repository, mock_collection):
        """Test cleanup with default 7 days."""
        # Arrange
        mock_collection.delete_many.return_value = MagicMock(deleted_count=3)
        
        # Act
        deleted_count = await repository.cleanup_old_completed_sessions()
        
        # Assert
        assert deleted_count == 3
        mock_collection.delete_many.assert_called_once()
        call_args = mock_collection.delete_many.call_args[0][0]
        assert call_args["state"] == SessionState.COMPLETED.value
        assert "updated_at" in call_args
    
    @pytest.mark.asyncio
    async def test_cleanup_old_completed_custom_days(self, repository, mock_collection):
        """Test cleanup with custom number of days."""
        # Arrange
        mock_collection.delete_many.return_value = MagicMock(deleted_count=10)
        
        # Act
        deleted_count = await repository.cleanup_old_completed_sessions(days=30)
        
        # Assert
        assert deleted_count == 10
        mock_collection.delete_many.assert_called_once()


class TestStateTransition:
    """Test session state transitions."""
    
    @pytest.mark.asyncio
    async def test_transition_state_success(self, repository, mock_collection):
        """Test successful state transition."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        # Act
        success = await repository.transition_state(
            session_id="test-session",
            from_state=SessionState.ACTIVE,
            to_state=SessionState.COMPLETED,
        )
        
        # Assert
        assert success is True
        mock_collection.update_one.assert_called_once()
        
        # Verify query matches expected state
        call_args = mock_collection.update_one.call_args[0]
        query = call_args[0]
        assert query["session_id"] == "test-session"
        assert query["state"] == SessionState.ACTIVE.value
        
        # Verify update sets new state
        update = call_args[1]
        assert update["$set"]["state"] == SessionState.COMPLETED.value
        assert "updated_at" in update["$set"]
    
    @pytest.mark.asyncio
    async def test_transition_state_wrong_current_state(self, repository, mock_collection):
        """Test transition fails when session not in expected state."""
        # Arrange - no documents matched
        mock_collection.update_one.return_value = MagicMock(matched_count=0)
        
        # Act
        success = await repository.transition_state(
            session_id="test-session",
            from_state=SessionState.ACTIVE,
            to_state=SessionState.COMPLETED,
        )
        
        # Assert
        assert success is False
    
    @pytest.mark.asyncio
    async def test_transition_to_awaiting_confirmation(self, repository, mock_collection):
        """Test transition to awaiting duplicate confirmation state."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        # Act
        success = await repository.transition_state(
            session_id="test-session",
            from_state=SessionState.ACTIVE,
            to_state=SessionState.AWAITING_DUPLICATE_CONFIRMATION,
        )
        
        # Assert
        assert success is True
        call_args = mock_collection.update_one.call_args[0]
        update = call_args[1]
        assert update["$set"]["state"] == SessionState.AWAITING_DUPLICATE_CONFIRMATION.value


class TestSessionStats:
    """Test session statistics retrieval."""
    
    @pytest.mark.asyncio
    async def test_get_session_stats(self, repository, mock_collection):
        """Test retrieving session statistics."""
        # Arrange
        mock_cursor = AsyncMock()
        mock_cursor.to_list.return_value = [
            {"_id": "active", "count": 10},
            {"_id": "completed", "count": 25},
            {"_id": "expired", "count": 5},
        ]
        mock_collection.aggregate.return_value = mock_cursor
        
        # Act
        stats = await repository.get_session_stats()
        
        # Assert
        assert stats["active"] == 10
        assert stats["completed"] == 25
        assert stats["expired"] == 5
        assert stats["total"] == 40
        mock_collection.aggregate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_session_stats_empty(self, repository, mock_collection):
        """Test statistics when no sessions exist."""
        # Arrange
        mock_cursor = AsyncMock()
        mock_cursor.to_list.return_value = []
        mock_collection.aggregate.return_value = mock_cursor
        
        # Act
        stats = await repository.get_session_stats()
        
        # Assert
        assert stats["total"] == 0


class TestExtendSessionTTL:
    """Test session TTL extension."""
    
    @pytest.mark.asyncio
    async def test_extend_ttl_success(self, repository, mock_collection):
        """Test successful TTL extension."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        # Act
        success = await repository.extend_session_ttl(
            session_id="test-session",
            minutes=30,
        )
        
        # Assert
        assert success is True
        mock_collection.update_one.assert_called_once()
        
        # Verify update sets new expires_at
        call_args = mock_collection.update_one.call_args[0]
        update = call_args[1]
        assert "expires_at" in update["$set"]
        assert "updated_at" in update["$set"]
    
    @pytest.mark.asyncio
    async def test_extend_ttl_custom_minutes(self, repository, mock_collection):
        """Test TTL extension with custom minutes."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        # Act
        success = await repository.extend_session_ttl(
            session_id="test-session",
            minutes=60,
        )
        
        # Assert
        assert success is True
    
    @pytest.mark.asyncio
    async def test_extend_ttl_session_not_found(self, repository, mock_collection):
        """Test TTL extension when session doesn't exist."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(matched_count=0)
        
        # Act
        success = await repository.extend_session_ttl(
            session_id="nonexistent-session",
            minutes=30,
        )
        
        # Assert
        assert success is False


class TestStateTransitionScenarios:
    """Test various state transition scenarios."""
    
    @pytest.mark.asyncio
    async def test_active_to_completed(self, repository, mock_collection):
        """Test normal completion flow."""
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        success = await repository.transition_state(
            "session-1",
            SessionState.ACTIVE,
            SessionState.COMPLETED,
        )
        
        assert success is True
    
    @pytest.mark.asyncio
    async def test_active_to_awaiting_confirmation(self, repository, mock_collection):
        """Test transition to duplicate confirmation."""
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        success = await repository.transition_state(
            "session-1",
            SessionState.ACTIVE,
            SessionState.AWAITING_DUPLICATE_CONFIRMATION,
        )
        
        assert success is True
    
    @pytest.mark.asyncio
    async def test_awaiting_confirmation_to_completed(self, repository, mock_collection):
        """Test user confirms duplicate."""
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        success = await repository.transition_state(
            "session-1",
            SessionState.AWAITING_DUPLICATE_CONFIRMATION,
            SessionState.COMPLETED,
        )
        
        assert success is True
    
    @pytest.mark.asyncio
    async def test_awaiting_confirmation_to_active(self, repository, mock_collection):
        """Test user declines duplicate."""
        mock_collection.update_one.return_value = MagicMock(matched_count=1)
        
        success = await repository.transition_state(
            "session-1",
            SessionState.AWAITING_DUPLICATE_CONFIRMATION,
            SessionState.ACTIVE,
        )
        
        assert success is True


# Made with Bob
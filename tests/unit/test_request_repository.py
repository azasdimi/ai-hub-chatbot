"""Unit tests for RequestRepository using TDD approach."""

from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId

from src.data.models.request import RequestDocument, RequestMetadata
from src.data.repositories.request_repository import RequestRepository


@pytest.fixture
def mock_collection():
    """Create a mock MongoDB collection."""
    collection = MagicMock()
    collection.insert_one = AsyncMock()
    collection.find_one = AsyncMock()
    collection.update_one = AsyncMock()
    collection.delete_one = AsyncMock()
    collection.find = MagicMock()
    return collection


@pytest.fixture
def repository(mock_collection):
    """Create a RequestRepository with mocked collection."""
    repo = RequestRepository(mock_collection)
    return repo


@pytest.fixture
def sample_request():
    """Create a sample RequestDocument for testing."""
    return RequestDocument(
        request_id="req-123",
        user_hash="hash-abc",
        request_data={
            "request_type": "database_access",
            "environment": "production",
            "justification": "Need access for debugging",
            "requester_name": "John Doe",
            "employee_id": "EMP001",
        },
        metadata=RequestMetadata(
            prompt_version="1.0",
            schema_version="1.0",
            created_at=datetime.now(timezone.utc),
            session_id="session-456",
        ),
    )


class TestRequestRepositoryCreate:
    """Test cases for creating requests."""

    @pytest.mark.asyncio
    async def test_create_request_success(self, repository, mock_collection, sample_request):
        """Test successful request creation."""
        # Arrange
        mock_collection.insert_one.return_value = MagicMock(
            inserted_id=ObjectId(), acknowledged=True
        )

        # Act
        result = await repository.create(sample_request)

        # Assert
        assert result == sample_request
        mock_collection.insert_one.assert_called_once()
        call_args = mock_collection.insert_one.call_args[0][0]
        assert call_args["request_id"] == "req-123"
        assert call_args["user_hash"] == "hash-abc"
        assert call_args["request_data"]["request_type"] == "database_access"

    @pytest.mark.asyncio
    async def test_create_request_with_minimal_data(self, repository, mock_collection):
        """Test creating request with minimal required fields."""
        # Arrange
        minimal_request = RequestDocument(
            request_id="req-minimal",
            user_hash="hash-minimal",
            request_data={},
            metadata=RequestMetadata(
                prompt_version="1.0",
                schema_version="1.0",
                created_at=datetime.now(timezone.utc),
                session_id="session-minimal",
            ),
        )
        mock_collection.insert_one.return_value = MagicMock(
            inserted_id=ObjectId(), acknowledged=True
        )

        # Act
        result = await repository.create(minimal_request)

        # Assert
        assert result == minimal_request
        mock_collection.insert_one.assert_called_once()


class TestRequestRepositoryGet:
    """Test cases for retrieving requests."""

    @pytest.mark.asyncio
    async def test_get_by_id_found(self, repository, mock_collection, sample_request):
        """Test retrieving an existing request by ID."""
        # Arrange
        mock_doc = sample_request.to_mongo()
        mock_collection.find_one.return_value = mock_doc

        # Act
        result = await repository.get_by_id("req-123")

        # Assert
        assert result is not None
        assert result.request_id == "req-123"
        assert result.user_hash == "hash-abc"
        mock_collection.find_one.assert_called_once_with({"request_id": "req-123"})

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, repository, mock_collection):
        """Test retrieving a non-existent request."""
        # Arrange
        mock_collection.find_one.return_value = None

        # Act
        result = await repository.get_by_id("non-existent")

        # Assert
        assert result is None
        mock_collection.find_one.assert_called_once_with({"request_id": "non-existent"})

    @pytest.mark.asyncio
    async def test_get_by_user_hash(self, repository, mock_collection, sample_request):
        """Test retrieving all requests for a user."""
        # Arrange
        mock_docs = [
            sample_request.to_mongo(),
            {
                **sample_request.to_mongo(),
                "request_id": "req-456",
            },
        ]
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=mock_docs)
        mock_collection.find.return_value = mock_cursor

        # Act
        results = await repository.get_by_user_hash("hash-abc")

        # Assert
        assert len(results) == 2
        assert results[0].request_id == "req-123"
        assert results[1].request_id == "req-456"
        assert all(r.user_hash == "hash-abc" for r in results)
        mock_collection.find.assert_called_once_with({"user_hash": "hash-abc"})

    @pytest.mark.asyncio
    async def test_get_by_user_hash_empty(self, repository, mock_collection):
        """Test retrieving requests for user with no requests."""
        # Arrange
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_collection.find.return_value = mock_cursor

        # Act
        results = await repository.get_by_user_hash("hash-empty")

        # Assert
        assert results == []
        mock_collection.find.assert_called_once_with({"user_hash": "hash-empty"})


class TestRequestRepositoryUpdate:
    """Test cases for updating requests."""

    @pytest.mark.asyncio
    async def test_update_request_success(self, repository, mock_collection, sample_request):
        """Test successful request update."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(
            matched_count=1, modified_count=1
        )

        # Act
        result = await repository.update(sample_request)

        # Assert
        assert result is True
        mock_collection.update_one.assert_called_once()
        call_args = mock_collection.update_one.call_args
        assert call_args[0][0] == {"request_id": "req-123"}
        assert "$set" in call_args[0][1]

    @pytest.mark.asyncio
    async def test_update_request_not_found(self, repository, mock_collection, sample_request):
        """Test updating a non-existent request."""
        # Arrange
        mock_collection.update_one.return_value = MagicMock(
            matched_count=0, modified_count=0
        )

        # Act
        result = await repository.update(sample_request)

        # Assert
        assert result is False
        mock_collection.update_one.assert_called_once()


class TestRequestRepositoryDelete:
    """Test cases for deleting requests."""

    @pytest.mark.asyncio
    async def test_delete_request_success(self, repository, mock_collection):
        """Test successful request deletion."""
        # Arrange
        mock_collection.delete_one.return_value = MagicMock(deleted_count=1)

        # Act
        result = await repository.delete("req-123")

        # Assert
        assert result is True
        mock_collection.delete_one.assert_called_once_with({"request_id": "req-123"})

    @pytest.mark.asyncio
    async def test_delete_request_not_found(self, repository, mock_collection):
        """Test deleting a non-existent request."""
        # Arrange
        mock_collection.delete_one.return_value = MagicMock(deleted_count=0)

        # Act
        result = await repository.delete("non-existent")

        # Assert
        assert result is False
        mock_collection.delete_one.assert_called_once_with({"request_id": "non-existent"})


class TestRequestRepositoryQuery:
    """Test cases for querying requests."""

    @pytest.mark.asyncio
    async def test_find_by_field(self, repository, mock_collection, sample_request):
        """Test finding requests by a specific field."""
        # Arrange
        mock_docs = [sample_request.to_mongo()]
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=mock_docs)
        mock_collection.find.return_value = mock_cursor

        # Act
        results = await repository.find_by_field("request_data.request_type", "database_access")

        # Assert
        assert len(results) == 1
        assert results[0].request_type == "database_access"
        mock_collection.find.assert_called_once_with(
            {"request_data.request_type": "database_access"}
        )

    @pytest.mark.asyncio
    async def test_find_by_multiple_fields(self, repository, mock_collection, sample_request):
        """Test finding requests by multiple fields."""
        # Arrange
        mock_docs = [sample_request.to_mongo()]
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=mock_docs)
        mock_collection.find.return_value = mock_cursor

        # Act
        query = {
            "request_data.request_type": "database_access",
            "request_data.environment": "production",
        }
        results = await repository.find_by_query(query)

        # Assert
        assert len(results) == 1
        assert results[0].request_type == "database_access"
        assert results[0].environment == "production"
        mock_collection.find.assert_called_once_with(query)

    @pytest.mark.asyncio
    async def test_count_by_user_hash(self, repository, mock_collection):
        """Test counting requests for a user."""
        # Arrange
        mock_collection.count_documents = AsyncMock(return_value=5)

        # Act
        count = await repository.count_by_user_hash("hash-abc")

        # Assert
        assert count == 5
        mock_collection.count_documents.assert_called_once_with({"user_hash": "hash-abc"})

    @pytest.mark.asyncio
    async def test_exists_by_id(self, repository, mock_collection):
        """Test checking if a request exists."""
        # Arrange
        mock_collection.count_documents = AsyncMock(return_value=1)

        # Act
        exists = await repository.exists("req-123")

        # Assert
        assert exists is True
        mock_collection.count_documents.assert_called_once_with(
            {"request_id": "req-123"}, limit=1
        )

    @pytest.mark.asyncio
    async def test_exists_by_id_not_found(self, repository, mock_collection):
        """Test checking if a non-existent request exists."""
        # Arrange
        mock_collection.count_documents = AsyncMock(return_value=0)

        # Act
        exists = await repository.exists("non-existent")

        # Assert
        assert exists is False
        mock_collection.count_documents.assert_called_once_with(
            {"request_id": "non-existent"}, limit=1
        )


class TestRequestRepositoryEdgeCases:
    """Test edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_create_with_special_characters(self, repository, mock_collection):
        """Test creating request with special characters in data."""
        # Arrange
        special_request = RequestDocument(
            request_id="req-special",
            user_hash="hash-special",
            request_data={
                "justification": "Need access for 'testing' & \"debugging\" <script>alert('xss')</script>",
                "special_chars": "!@#$%^&*()_+-=[]{}|;:',.<>?/~`",
            },
            metadata=RequestMetadata(
                prompt_version="1.0",
                schema_version="1.0",
                created_at=datetime.now(timezone.utc),
                session_id="session-special",
            ),
        )
        mock_collection.insert_one.return_value = MagicMock(
            inserted_id=ObjectId(), acknowledged=True
        )

        # Act
        result = await repository.create(special_request)

        # Assert
        assert result == special_request
        mock_collection.insert_one.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_with_nested_data(self, repository, mock_collection):
        """Test retrieving request with deeply nested data."""
        # Arrange
        nested_doc = {
            "request_id": "req-nested",
            "user_hash": "hash-nested",
            "request_data": {
                "level1": {
                    "level2": {
                        "level3": "deep value",
                    },
                },
            },
            "metadata": {
                "prompt_version": "1.0",
                "schema_version": "1.0",
                "created_at": datetime.now(timezone.utc),
                "session_id": "session-nested",
            },
        }
        mock_collection.find_one.return_value = nested_doc

        # Act
        result = await repository.get_by_id("req-nested")

        # Assert
        assert result is not None
        assert result.request_data["level1"]["level2"]["level3"] == "deep value"

# Made with Bob

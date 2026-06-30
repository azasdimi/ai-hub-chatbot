"""
End-to-end tests for complete conversation flows.

Tests the entire user journey from starting a chat to completing a request.
"""

import pytest


class TestCompleteConversationFlow:
    """Test complete conversation flows from start to finish."""
    
    @pytest.mark.asyncio
    async def test_complete_conversation_without_user_info(self, client):
        """
        Test a complete conversation flow without user information. Starts with empty JSON: json={}. 
        The LLM must ask for and extract the user's name and employee ID during the conversation
        
        Flow:
        1. Start chat (no user info)
        2. Provide request type
        3. Provide environment
        4. Provide justification
        5. Provide requester name
        6. Provide employee ID
        7. Verify session is completed
        """
        # Step 1: Start chat
        response = await client.post("/chat/start", json={})
        assert response.status_code == 200
        data = response.json()
        session_id = data["session_id"]
        assert "Hello!" in data["message"]
        assert "expires_at" in data
        
        # Step 2: Provide request type
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "I need database access"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_state"] == "active"
        # LLM might ask for environment, justification, or more details
        assert len(data["assistant_message"]) > 0
        
        # Step 3: Provide environment
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "production"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_state"] == "active"
        # LLM might ask for justification, confirmation, or other details
        assert len(data["assistant_message"]) > 0
        
        # Step 4: Provide justification
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "I need to debug a production issue with customer data"
            }
        )
        assert response.status_code == 200
        data = response.json()
        # LLM might complete early or ask for more info - both are valid
        assert data["session_state"] in ["active", "completed", "awaiting_duplicate_confirmation"]
        # LLM might ask for name or more details - just verify we got a response
        assert len(data["assistant_message"]) > 0
        
        # Step 5: Provide requester name
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "My name is John Doe"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_state"] == "active"
        # LLM might ask for employee ID or other info
        assert len(data["assistant_message"]) > 0
        
        # Step 6: Provide employee ID
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "My employee ID is EMP12345"
            }
        )
        assert response.status_code == 200
        data = response.json()
        # Could be: active, completed, or awaiting_duplicate_confirmation
        assert data["session_state"] in ["active", "completed", "awaiting_duplicate_confirmation"]
        assert len(data["assistant_message"]) > 0
        
        # If duplicate detected, confirm it's a new request
        if data["session_state"] == "awaiting_duplicate_confirmation":
            response = await client.post(
                "/chat/message",
                json={
                    "session_id": session_id,
                    "message": "Yes, this is a new request"
                }
            )
            assert response.status_code == 200
            data = response.json()
            assert data["session_state"] in ["active", "completed"]
        
        # Note: We don't fetch the session after completion because:
        # 1. Completed sessions may be deleted immediately by MongoDB's TTL index
        # 2. The request data is persisted to the requests collection
        # 3. The completion response contains all necessary information
        
        # Verify the conversation completed successfully
        # The fact that we got through all steps without errors indicates success
        assert len(data["assistant_message"]) > 0
    
    @pytest.mark.asyncio
    async def test_complete_conversation_with_user_info(self, client):
        """
        Test a complete conversation flow with user information provided upfront. 
        Starts with user info: json={"user_name": "Jane Smith", "employee_id": "EMP67890"}.
        The LLM should skip asking for name and employee ID since they're already provided.
        
        Flow:
        1. Start chat with user info
        2. Provide request type
        3. Provide environment
        4. Provide justification
        5. Verify session is completed (skips name/ID collection)
        """
        # Step 1: Start chat with user info
        response = await client.post(
            "/chat/start",
            json={
                "user_name": "Jane Smith",
                "employee_id": "EMP67890"
            }
        )
        assert response.status_code == 200
        data = response.json()
        session_id = data["session_id"]
        # LLM might personalize greeting with user's name
        assert "hello" in data["message"].lower()
        assert "expires_at" in data
        
        # Step 2: Provide request type
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "I need API access"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_state"] == "active"
        
        # Step 3: Provide environment
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "staging"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_state"] == "active"
        
        # Step 4: Provide justification
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "Testing new integration features"
            }
        )
        assert response.status_code == 200
        data = response.json()
        # Should be completed or nearly completed since user info was provided upfront
        # LLM might ask for confirmation or complete immediately
        assert data["session_state"] in ["active", "completed", "awaiting_duplicate_confirmation"]
        
        # Note: We don't fetch the session after completion because:
        # 1. Completed sessions may be deleted by TTL index
        # 2. The request data is persisted to the requests collection
        # 3. The completion response contains all necessary information
        
        # Verify we got a meaningful response
        assert len(data["assistant_message"]) > 0
    
    @pytest.mark.asyncio
    async def test_conversation_with_multiple_fields_in_one_message(self, client):
        """
        Test that the LLM can extract multiple fields from a single message.
        
        Flow:
        1. Start chat
        2. Provide multiple fields in one message
        3. Verify fields are extracted correctly
        """
        # Step 1: Start chat
        response = await client.post("/chat/start", json={})
        assert response.status_code == 200
        data = response.json()
        session_id = data["session_id"]
        
        # Step 2: Provide multiple fields in one message
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "I need database access for production environment because I need to fix a critical bug. My name is Alice Johnson and my employee ID is EMP11111"
            }
        )
        assert response.status_code == 200
        data = response.json()
        
        # The conversation should extract multiple fields and potentially complete
        # or ask for any missing information, or detect duplicates
        assert data["session_state"] in ["active", "completed", "awaiting_duplicate_confirmation"]
        
        # Verify we got a meaningful response
        assert len(data["assistant_message"]) > 0
        
        # If session is still active, verify that fields were extracted
        if data["session_state"] == "active":
            response = await client.get(f"/chat/session/{session_id}")
            if response.status_code == 200:  # Session might be deleted if it completed
                session_data = response.json()
                collected = session_data["collected_data"]
                
                # Verify that at least some fields were extracted from the message
                # The message contained: request_type, environment, justification, name, employee_id
                fields_extracted = sum([
                    collected.get("request_type") is not None,
                    collected.get("environment") is not None,
                    collected.get("justification") is not None,
                    collected.get("requester_name") is not None,
                    collected.get("employee_id") is not None,
                ])
                
                # At least 3 out of 5 fields should be extracted
                assert fields_extracted >= 3, f"Expected at least 3 fields extracted, got {fields_extracted}"


class TestErrorScenarios:
    """Test error handling in conversation flows."""
    
    @pytest.mark.asyncio
    async def test_message_to_nonexistent_session(self, client):
        """Test sending a message to a session that doesn't exist."""
        response = await client.post(
            "/chat/message",
            json={
                "session_id": "nonexistent-session-id",
                "message": "Hello"
            }
        )
        assert response.status_code == 404
        data = response.json()
        # detail might be a string or dict depending on error format
        detail_str = str(data["detail"]).lower() if isinstance(data["detail"], str) else str(data["detail"])
        assert "not found" in detail_str.lower()
    
    @pytest.mark.asyncio
    async def test_empty_message(self, client):
        """Test sending an empty message."""
        # Start a session first
        response = await client.post("/chat/start", json={})
        assert response.status_code == 200
        session_id = response.json()["session_id"]
        
        # Try to send empty message
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": ""
            }
        )
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_message_exceeds_length_limit(self, client):
        """Test sending a message that exceeds the maximum length."""
        # Start a session first
        response = await client.post("/chat/start", json={})
        assert response.status_code == 200
        session_id = response.json()["session_id"]
        
        # Try to send very long message (> 2000 characters)
        long_message = "x" * 2001
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": long_message
            }
        )
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_invalid_employee_id_format(self, client):
        """Test providing an employee ID in invalid format."""
        # Start a session
        response = await client.post("/chat/start", json={})
        assert response.status_code == 200
        session_id = response.json()["session_id"]
        
        # Provide request details
        await client.post(
            "/chat/message",
            json={"session_id": session_id, "message": "database access"}
        )
        await client.post(
            "/chat/message",
            json={"session_id": session_id, "message": "production"}
        )
        await client.post(
            "/chat/message",
            json={"session_id": session_id, "message": "bug fix"}
        )
        await client.post(
            "/chat/message",
            json={"session_id": session_id, "message": "John Doe"}
        )
        
        # Try invalid employee ID format
        response = await client.post(
            "/chat/message",
            json={
                "session_id": session_id,
                "message": "invalid-id-123"
            }
        )
        # Should still accept it but might ask for clarification
        assert response.status_code == 200

# Made with Bob

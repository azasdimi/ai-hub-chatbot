"""
Conversation Service for managing chatbot interactions.

This service orchestrates the conversation flow between users and the LLM,
handling field collection, state management, and response generation.
"""

import json
import re
from datetime import datetime, timezone
from typing import Any

import yaml

from src.core.exceptions import LLMResponseError
from src.data.models.session import Message, SessionDocument, SessionState
from src.llm.client import LLMClient


class ConversationService:
    """
    Service for managing conversation flow and field collection.
    
    Responsibilities:
    - Load and manage prompts from configuration
    - Track which fields have been collected
    - Generate appropriate questions based on conversation state
    - Extract structured data from user responses
    - Determine when conversation is complete
    """
    
    def __init__(self, llm_client: LLMClient, prompts_path: str = "config/prompts.yaml"):
        """
        Initialize the conversation service.
        
        Args:
            llm_client: LLM client for generating responses
            prompts_path: Path to prompts configuration file
        """
        self.llm_client = llm_client
        self.prompts = self._load_prompts(prompts_path)
        self.field_order = self.prompts.get("field_order", [])
        self.fields_config = self.prompts.get("fields_to_collect", {})
    
    def _load_prompts(self, path: str) -> dict[str, Any]:
        """Load prompts from YAML configuration file."""
        with open(path, "r") as f:
            return yaml.safe_load(f)
    
    async def process_message(
        self,
        session: SessionDocument,
        user_message: str,
    ) -> tuple[str, dict[str, Any]]:
        """
        Process a user message and generate an assistant response.
        
        This is the main entry point for conversation processing. It:
        1. Extracts any field values from the user's message
        2. Updates the session's collected data
        3. Determines the next question or completion message
        4. Returns the assistant's response and updated collected data
        
        Args:
            session: Current session document
            user_message: User's message content
            
        Returns:
            Tuple of (assistant_response, updated_collected_data)
            
        Raises:
            LLMResponseError: If LLM fails to generate response
        """
        # Extract field values from user message
        extracted_fields = await self._extract_fields(
            user_message=user_message,
            conversation_history=session.conversation_history,
            collected_data=session.collected_data,
        )
        
        # Update collected data with extracted fields
        updated_data = {**session.collected_data, **extracted_fields}
        
        # Check if all fields are collected
        if self._is_complete(updated_data):
            # Generate completion message
            response = self._generate_completion_message(updated_data)
            return response, updated_data
        
        # Generate next question
        response = await self._generate_next_question(
            collected_data=updated_data,
            last_message=user_message,
            conversation_history=session.conversation_history,
        )
        
        return response, updated_data
    
    async def _extract_fields(
        self,
        user_message: str,
        conversation_history: list[Message],
        collected_data: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Extract field values from user's message using LLM.
        
        Uses the extraction prompt to identify which fields (if any)
        can be extracted from the user's message based on context.
        
        Args:
            user_message: User's message content
            conversation_history: Previous conversation messages
            collected_data: Already collected field values
            
        Returns:
            Dictionary of extracted field values
        """
        # Build fields description
        remaining_fields = [
            field for field in self.field_order
            if field not in collected_data
        ]
        
        if not remaining_fields:
            return {}
        
        fields_description = "\n".join([
            f"- {field}: {self.fields_config[field]['question']}"
            for field in remaining_fields
        ])
        
        # Build conversation context (last 3 messages)
        recent_history = conversation_history[-6:] if len(conversation_history) > 6 else conversation_history
        history_text = "\n".join([
            f"{msg.role}: {msg.content}"
            for msg in recent_history
        ])
        
        # Create extraction prompt
        extraction_prompt = self.prompts["extraction_prompt"].format(
            user_message=user_message,
            conversation_history=history_text,
            fields_description=fields_description,
        )
        
        try:
            # Call LLM to extract fields
            response = await self.llm_client.generate(
                prompt=extraction_prompt,
                system_prompt=self.prompts["system_prompt"],
                temperature=0.3,  # Lower temperature for more consistent extraction
                max_tokens=200,
            )
            
            # Parse JSON response
            extracted = self._parse_json_response(response.content)
            
            # Validate extracted fields
            validated = {}
            for field, value in extracted.items():
                if field in remaining_fields and value:
                    # Basic validation - ensure non-empty string
                    if isinstance(value, str) and value.strip():
                        validated[field] = value.strip()
            
            return validated
            
        except Exception as e:
            # If extraction fails, return empty dict (graceful degradation)
            # The conversation will continue with next question
            return {}
    
    def _parse_json_response(self, content: str) -> dict[str, Any]:
        """
        Parse JSON from LLM response, handling markdown code blocks.
        
        LLMs often wrap JSON in markdown code blocks like:
        ```json
        {"field": "value"}
        ```
        
        This method extracts the JSON regardless of formatting.
        """
        # Try to find JSON in markdown code block
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # Try to find JSON object directly
            json_match = re.search(r'\{.*?\}', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                return {}
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            return {}
    
    async def _generate_next_question(
        self,
        collected_data: dict[str, Any],
        last_message: str,
        conversation_history: list[Message],
    ) -> str:
        """
        Generate the next question to ask based on conversation state.
        
        Determines which field to ask about next and generates a natural,
        contextual question using the LLM.
        
        Args:
            collected_data: Fields already collected
            last_message: User's last message
            conversation_history: Previous conversation messages
            
        Returns:
            Assistant's next question
        """
        # Find next field to collect
        next_field = None
        for field in self.field_order:
            if field not in collected_data:
                next_field = field
                break
        
        if next_field is None:
            # All fields collected (shouldn't reach here, but handle gracefully)
            return self._generate_completion_message(collected_data)
        
        # Build prompt for next question
        collected_fields_text = "\n".join([
            f"- {field}: {value}"
            for field, value in collected_data.items()
        ])
        
        remaining_fields_text = "\n".join([
            f"- {field}: {self.fields_config[field]['question']}"
            for field in self.field_order
            if field not in collected_data
        ])
        
        next_question_prompt = self.prompts["next_question_prompt"].format(
            collected_fields=collected_fields_text or "None yet",
            remaining_fields=remaining_fields_text,
            last_message=last_message,
        )
        
        try:
            # Generate contextual question
            response = await self.llm_client.generate(
                prompt=next_question_prompt,
                system_prompt=self.prompts["system_prompt"],
                temperature=0.7,  # Higher temperature for more natural responses
                max_tokens=150,
            )
            
            return response.content.strip()
            
        except Exception as e:
            # Fallback to default question if LLM fails
            return self.fields_config[next_field]["question"]
    
    def _is_complete(self, collected_data: dict[str, Any]) -> bool:
        """
        Check if all required fields have been collected.
        
        Args:
            collected_data: Currently collected field values
            
        Returns:
            True if all fields in field_order are present
        """
        return all(field in collected_data for field in self.field_order)
    
    def _generate_completion_message(self, collected_data: dict[str, Any]) -> str:
        """
        Generate completion message when all fields are collected.
        
        Args:
            collected_data: All collected field values
            
        Returns:
            Completion message with summary
        """
        return self.prompts["completion_prompt"].format(**collected_data)
    
    def get_next_field(self, collected_data: dict[str, Any]) -> str | None:
        """
        Get the next field that needs to be collected.
        
        Args:
            collected_data: Currently collected field values
            
        Returns:
            Next field name or None if all fields collected
        """
        for field in self.field_order:
            if field not in collected_data:
                return field
        return None
    
    def get_field_question(self, field_name: str) -> str:
        """
        Get the default question for a specific field.
        
        Args:
            field_name: Name of the field
            
        Returns:
            Question text for the field
        """
        return self.fields_config.get(field_name, {}).get("question", "")
    
    def get_completion_percentage(self, collected_data: dict[str, Any]) -> float:
        """
        Calculate completion percentage of field collection.
        
        Args:
            collected_data: Currently collected field values
            
        Returns:
            Percentage (0.0 to 100.0) of fields collected
        """
        if not self.field_order:
            return 100.0
        
        collected_count = sum(1 for field in self.field_order if field in collected_data)
        return (collected_count / len(self.field_order)) * 100.0


# Made with Bob
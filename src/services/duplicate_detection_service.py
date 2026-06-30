"""
Duplicate Detection Service for identifying similar engineering requests.

This service uses LLM-based similarity comparison to detect potential
duplicate requests from the same user, helping prevent redundant submissions.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from src.core.config import get_settings
from src.data.models.request import RequestDocument
from src.data.repositories.request_repository import RequestRepository
from src.llm.client import LLMClient


class DuplicateDetectionService:
    """
    Service for detecting duplicate engineering requests.
    
    Uses a two-phase approach:
    1. Hash-based filtering: Quick lookup of requests from same user
    2. LLM-based similarity: Semantic comparison of request content
    
    This prevents users from accidentally submitting the same request
    multiple times while allowing legitimate similar requests.
    """
    
    def __init__(
        self,
        llm_client: LLMClient,
        request_repository: RequestRepository,
        prompts: dict[str, Any],
    ):
        """
        Initialize duplicate detection service.
        
        Args:
            llm_client: LLM client for similarity comparison
            request_repository: Repository for querying previous requests
            prompts: Prompts configuration (from prompts.yaml)
        """
        self.llm_client = llm_client
        self.request_repository = request_repository
        self.prompts = prompts
        self.settings = get_settings()
    
    async def check_for_duplicates(
        self,
        user_hash: str,
        request_data: dict[str, Any],
    ) -> tuple[bool, RequestDocument | None]:
        """
        Check if a similar request exists for this user.
        
        This is the main entry point for duplicate detection. It:
        1. Queries recent requests from the same user (by hash)
        2. Compares each request using LLM similarity check
        3. Returns first duplicate found (if any)
        
        Args:
            user_hash: SHA-256 hash of user identity (name + employee_id)
            request_data: Current request data to check
            
        Returns:
            Tuple of (is_duplicate, duplicate_request)
            - is_duplicate: True if similar request found
            - duplicate_request: The similar request document (or None)
            
        Example:
            >>> is_dup, dup_req = await service.check_for_duplicates(
            ...     user_hash="abc123...",
            ...     request_data={
            ...         "request_type": "infrastructure-provisioning",
            ...         "environment": "production",
            ...         "justification": "Q4 launch scaling"
            ...     }
            ... )
            >>> if is_dup:
            ...     print(f"Similar request found: {dup_req.request_id}")
        """
        # Get duplicate check window from config
        check_days = self.prompts.get("conversation_config", {}).get(
            "duplicate_check_days", 30
        )
        
        # Calculate cutoff date
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=check_days)
        
        # Query recent requests from same user
        recent_requests = await self.request_repository.get_by_user_hash(
            user_hash=user_hash,
            since=cutoff_date,
        )
        
        # If no recent requests, no duplicates possible
        if not recent_requests:
            return False, None
        
        # Check each recent request for similarity
        for previous_request in recent_requests:
            is_similar = await self._compare_requests(
                current_request=request_data,
                previous_request=previous_request,
            )
            
            if is_similar:
                return True, previous_request
        
        # No duplicates found
        return False, None
    
    async def _compare_requests(
        self,
        current_request: dict[str, Any],
        previous_request: RequestDocument,
    ) -> bool:
        """
        Compare two requests using LLM to determine similarity.
        
        Uses the duplicate_check_prompt from config to ask the LLM
        whether two requests are similar enough to be considered duplicates.
        
        Args:
            current_request: Current request data (dict)
            previous_request: Previous request document from database
            
        Returns:
            True if requests are similar (duplicate), False otherwise
        """
        # Extract previous request data
        prev_data = previous_request.request_data
        
        # Build comparison prompt
        prompt = self.prompts["duplicate_check_prompt"].format(
            prev_request_type=prev_data.get("request_type", "unknown"),
            prev_environment=prev_data.get("environment", "unknown"),
            prev_justification=prev_data.get("justification", "unknown"),
            prev_date=previous_request.created_at.strftime("%Y-%m-%d"),
            curr_request_type=current_request.get("request_type", "unknown"),
            curr_environment=current_request.get("environment", "unknown"),
            curr_justification=current_request.get("justification", "unknown"),
        )
        
        try:
            # Ask LLM to compare
            response = await self.llm_client.generate(
                prompt=prompt,
                system_prompt=self.prompts["system_prompt"],
                temperature=0.3,  # Low temperature for consistent classification
                max_tokens=10,  # Only need "SIMILAR" or "DIFFERENT"
            )
            
            # Parse response
            content = response.content.strip().upper()
            
            # Check if LLM says they're similar
            return "SIMILAR" in content
            
        except Exception as e:
            # If LLM fails, err on the side of caution (no duplicate)
            # This prevents false positives from blocking legitimate requests
            return False
    
    def create_duplicate_confirmation_message(
        self,
        duplicate_request: RequestDocument,
    ) -> str:
        """
        Create a message asking user to confirm if they want to proceed.
        
        Args:
            duplicate_request: The similar request that was found
            
        Returns:
            Formatted confirmation message
        """
        prev_data = duplicate_request.request_data
        
        return self.prompts["duplicate_confirmation_prompt"].format(
            previous_date=duplicate_request.created_at.strftime("%Y-%m-%d"),
            request_type=prev_data.get("request_type", "unknown"),
            environment=prev_data.get("environment", "unknown"),
            justification=prev_data.get("justification", "unknown"),
        )
    
    def extract_request_fingerprint(self, request_data: dict[str, Any]) -> dict[str, Any]:
        """
        Extract key fields for duplicate comparison.
        
        Creates a "fingerprint" of the request containing only the fields
        relevant for duplicate detection (type, environment, justification).
        
        Args:
            request_data: Full request data
            
        Returns:
            Fingerprint dict with key fields
        """
        return {
            "request_type": request_data.get("request_type"),
            "environment": request_data.get("environment"),
            "justification": request_data.get("justification"),
        }
    
    async def get_user_request_count(
        self,
        user_hash: str,
        days: int = 30,
    ) -> int:
        """
        Get count of requests from user in last N days.
        
        Useful for rate limiting or detecting abuse.
        
        Args:
            user_hash: User's identity hash
            days: Number of days to look back
            
        Returns:
            Count of requests
        """
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        requests = await self.request_repository.get_by_user_hash(
            user_hash=user_hash,
            since=cutoff_date,
        )
        return len(requests)
    
    async def get_recent_requests_summary(
        self,
        user_hash: str,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Get summary of user's recent requests.
        
        Useful for showing user their request history.
        
        Args:
            user_hash: User's identity hash
            limit: Maximum number of requests to return
            
        Returns:
            List of request summaries
        """
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=30)
        requests = await self.request_repository.get_by_user_hash(
            user_hash=user_hash,
            since=cutoff_date,
        )
        
        # Sort by date (newest first) and limit
        requests.sort(key=lambda r: r.created_at, reverse=True)
        requests = requests[:limit]
        
        # Create summaries
        summaries = []
        for req in requests:
            data = req.request_data
            summaries.append({
                "request_id": req.request_id,
                "request_type": data.get("request_type"),
                "environment": data.get("environment"),
                "created_at": req.created_at.isoformat(),
                "status": req.status,
            })
        
        return summaries


# Made with Bob
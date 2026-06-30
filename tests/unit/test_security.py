"""
Unit tests for security utilities.

Tests hash generation, normalization, and validation for
privacy-preserving duplicate detection.
"""

import pytest
from unittest.mock import patch

from src.core.security import create_user_hash, validate_hash


class TestCreateUserHash:
    """Test user hash generation."""
    
    def test_create_hash_basic(self):
        """Test basic hash generation."""
        hash_value = create_user_hash("John Smith", "EMP12345")
        
        # Should return 64-character hex string (SHA-256)
        assert isinstance(hash_value, str)
        assert len(hash_value) == 64
        assert all(c in "0123456789abcdef" for c in hash_value)
    
    def test_create_hash_deterministic(self):
        """Test that same inputs produce same hash."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("John Smith", "EMP12345")
        
        assert hash1 == hash2
    
    def test_create_hash_different_inputs(self):
        """Test that different inputs produce different hashes."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("Jane Doe", "EMP67890")
        
        assert hash1 != hash2
    
    def test_name_normalization_case_insensitive(self):
        """Test that name is case-insensitive."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("john smith", "EMP12345")
        hash3 = create_user_hash("JOHN SMITH", "EMP12345")
        
        assert hash1 == hash2 == hash3
    
    def test_name_normalization_whitespace(self):
        """Test that name handles whitespace variations."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash(" John Smith ", "EMP12345")
        hash3 = create_user_hash("  John   Smith  ", "EMP12345")
        
        # Leading/trailing whitespace should be normalized
        assert hash1 == hash2
        # Internal whitespace is removed
        assert hash1 == hash3
    
    def test_name_normalization_no_spaces(self):
        """Test that name handles missing spaces."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("JohnSmith", "EMP12345")
        
        # Both should produce same hash (spaces removed)
        assert hash1 == hash2
    
    def test_employee_id_normalization_case(self):
        """Test that employee ID is case-insensitive."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("John Smith", "emp12345")
        hash3 = create_user_hash("John Smith", "Emp12345")
        
        assert hash1 == hash2 == hash3
    
    def test_employee_id_normalization_whitespace(self):
        """Test that employee ID handles whitespace."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("John Smith", " EMP12345 ")
        hash3 = create_user_hash("John Smith", "  EMP12345  ")
        
        assert hash1 == hash2 == hash3
    
    def test_combined_normalization(self):
        """Test that all normalizations work together."""
        # All these should produce the same hash
        variations = [
            ("John Smith", "EMP12345"),
            ("john smith", "emp12345"),
            (" John Smith ", " EMP12345 "),
            ("JOHN SMITH", "EMP12345"),
            ("JohnSmith", "emp12345"),
            ("  john   smith  ", "  emp12345  "),
        ]
        
        hashes = [create_user_hash(name, emp_id) for name, emp_id in variations]
        
        # All hashes should be identical
        assert len(set(hashes)) == 1
    
    def test_different_names_different_hashes(self):
        """Test that similar but different names produce different hashes."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("John Smyth", "EMP12345")  # Different spelling
        hash3 = create_user_hash("Jon Smith", "EMP12345")   # Different first name
        
        assert hash1 != hash2
        assert hash1 != hash3
        assert hash2 != hash3
    
    def test_different_employee_ids_different_hashes(self):
        """Test that different employee IDs produce different hashes."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("John Smith", "EMP12346")
        hash3 = create_user_hash("John Smith", "EMP99999")
        
        assert hash1 != hash2
        assert hash1 != hash3
        assert hash2 != hash3
    
    def test_empty_strings(self):
        """Test handling of empty strings."""
        # Should not raise error, but produce valid hash
        hash_value = create_user_hash("", "")
        
        assert isinstance(hash_value, str)
        assert len(hash_value) == 64
    
    def test_special_characters_in_name(self):
        """Test handling of special characters in name."""
        hash1 = create_user_hash("O'Brien", "EMP12345")
        hash2 = create_user_hash("Jean-Paul", "EMP12345")
        hash3 = create_user_hash("José García", "EMP12345")
        
        # Should produce valid hashes
        assert len(hash1) == 64
        assert len(hash2) == 64
        assert len(hash3) == 64
        
        # Should be different from each other
        assert hash1 != hash2 != hash3
    
    def test_unicode_characters(self):
        """Test handling of Unicode characters."""
        hash1 = create_user_hash("李明", "EMP12345")  # Chinese
        hash2 = create_user_hash("Müller", "EMP12345")  # German
        hash3 = create_user_hash("Владимир", "EMP12345")  # Russian
        
        # Should produce valid hashes
        assert len(hash1) == 64
        assert len(hash2) == 64
        assert len(hash3) == 64
    
    def test_very_long_inputs(self):
        """Test handling of very long inputs."""
        long_name = "A" * 1000
        long_id = "B" * 1000
        
        hash_value = create_user_hash(long_name, long_id)
        
        # Should still produce valid 64-character hash
        assert len(hash_value) == 64
    
    @patch('src.core.security.get_settings')
    def test_salt_affects_hash(self, mock_settings):
        """Test that different salts produce different hashes."""
        # Mock settings with different salts
        mock_settings.return_value.hash_salt = "salt1"
        hash1 = create_user_hash("John Smith", "EMP12345")
        
        mock_settings.return_value.hash_salt = "salt2"
        hash2 = create_user_hash("John Smith", "EMP12345")
        
        # Different salts should produce different hashes
        assert hash1 != hash2
    
    def test_hash_collision_resistance(self):
        """Test that similar inputs don't collide."""
        # Test various similar inputs
        test_cases = [
            ("John Smith", "EMP12345"),
            ("John Smith", "EMP12346"),
            ("John Smithh", "EMP12345"),
            ("Jon Smith", "EMP12345"),
            ("John Smit", "EMP12345"),
        ]
        
        hashes = [create_user_hash(name, emp_id) for name, emp_id in test_cases]
        
        # All hashes should be unique
        assert len(hashes) == len(set(hashes))


class TestValidateHash:
    """Test hash validation."""
    
    def test_validate_valid_hash(self):
        """Test validation of valid SHA-256 hash."""
        valid_hash = "a" * 64  # 64 hex characters
        assert validate_hash(valid_hash) is True
    
    def test_validate_real_hash(self):
        """Test validation of real generated hash."""
        hash_value = create_user_hash("John Smith", "EMP12345")
        assert validate_hash(hash_value) is True
    
    def test_validate_invalid_length_short(self):
        """Test validation rejects short strings."""
        short_hash = "a" * 63
        assert validate_hash(short_hash) is False
    
    def test_validate_invalid_length_long(self):
        """Test validation rejects long strings."""
        long_hash = "a" * 65
        assert validate_hash(long_hash) is False
    
    def test_validate_invalid_characters(self):
        """Test validation rejects non-hex characters."""
        invalid_hash = "g" * 64  # 'g' is not a hex character
        assert validate_hash(invalid_hash) is False
    
    def test_validate_mixed_case(self):
        """Test validation accepts mixed case hex."""
        mixed_case = "A" * 32 + "a" * 32
        assert validate_hash(mixed_case) is True
    
    def test_validate_empty_string(self):
        """Test validation rejects empty string."""
        assert validate_hash("") is False
    
    def test_validate_none(self):
        """Test validation rejects None."""
        assert validate_hash(None) is False
    
    def test_validate_non_string(self):
        """Test validation rejects non-string types."""
        assert validate_hash(12345) is False
        assert validate_hash([]) is False
        assert validate_hash({}) is False
    
    def test_validate_special_characters(self):
        """Test validation rejects special characters."""
        invalid_hash = "a" * 63 + "!"
        assert validate_hash(invalid_hash) is False


class TestHashSecurity:
    """Test security properties of hash function."""
    
    def test_hash_is_one_way(self):
        """Test that hash cannot be reversed (conceptual test)."""
        original_name = "John Smith"
        original_id = "EMP12345"
        hash_value = create_user_hash(original_name, original_id)
        
        # Hash should not contain original values
        assert original_name.lower() not in hash_value
        assert original_id.lower() not in hash_value
    
    def test_hash_avalanche_effect(self):
        """Test that small input changes produce very different hashes."""
        hash1 = create_user_hash("John Smith", "EMP12345")
        hash2 = create_user_hash("John Smith", "EMP12346")  # One character different
        
        # Count different characters
        differences = sum(c1 != c2 for c1, c2 in zip(hash1, hash2))
        
        # Should have significant differences (avalanche effect)
        # Expect at least 50% of characters to be different
        assert differences > 32  # More than half of 64 characters


class TestHashEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_null_bytes_in_input(self):
        """Test handling of null bytes."""
        hash_value = create_user_hash("John\x00Smith", "EMP12345")
        assert len(hash_value) == 64
    
    def test_newlines_in_input(self):
        """Test handling of newlines."""
        hash_value = create_user_hash("John\nSmith", "EMP12345")
        assert len(hash_value) == 64
    
    def test_tabs_in_input(self):
        """Test handling of tabs."""
        hash_value = create_user_hash("John\tSmith", "EMP12345")
        assert len(hash_value) == 64
    
    def test_only_whitespace_name(self):
        """Test handling of whitespace-only name."""
        hash_value = create_user_hash("   ", "EMP12345")
        assert len(hash_value) == 64
    
    def test_only_whitespace_employee_id(self):
        """Test handling of whitespace-only employee ID."""
        hash_value = create_user_hash("John Smith", "   ")
        assert len(hash_value) == 64


# Made with Bob
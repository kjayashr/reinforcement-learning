"""Tests for prompt loading, structure, and prompt-driven validation.

These tests validate that upgraded prompts:
1. Load correctly from files
2. Produce schema-compliant outputs (via mocked model responses)
3. Handle edge cases gracefully
4. Enforce validation constraints
"""

import pytest
import json
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

from src.extractor import PrincipleExtractor
from src.models.gemini import GeminiExtractor
from src.models.claude import ClaudeValidator
from src.schemas.principle import Principle, Source
from src.config import PROMPTS_DIR


class TestPromptFileLoading:
    """Tests for loading prompts from files."""

    def test_extraction_system_prompt_loads(self):
        """Should load extraction_system.txt prompt file."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_system.txt"
        
        # Act & Assert
        assert prompt_path.exists(), "extraction_system.txt should exist"
        prompt_content = prompt_path.read_text()
        assert len(prompt_content) > 0, "Prompt should not be empty"
        # Verify key sections exist
        assert "### Goal" in prompt_content or "## Goal" in prompt_content
        assert "JSON" in prompt_content.upper(), "Prompt should mention JSON format"

    def test_extraction_user_prompt_loads(self):
        """Should load extraction_user.txt prompt file."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_user.txt"
        
        # Act & Assert
        assert prompt_path.exists(), "extraction_user.txt should exist"
        prompt_content = prompt_path.read_text()
        assert len(prompt_content) > 0, "Prompt should not be empty"
        assert "{book}" in prompt_content, "Should contain template variables"
        assert "{author}" in prompt_content

    def test_validation_system_prompt_loads(self):
        """Should load validation_system.txt prompt file."""
        # Arrange
        prompt_path = PROMPTS_DIR / "validation_system.txt"
        
        # Act & Assert
        assert prompt_path.exists(), "validation_system.txt should exist"
        prompt_content = prompt_path.read_text()
        assert len(prompt_content) > 0, "Prompt should not be empty"
        assert "validation" in prompt_content.lower()

    def test_extractor_loads_system_prompt(self):
        """Should load extraction system prompt in PrincipleExtractor."""
        # Arrange & Act
        with patch("src.extractor.GeminiExtractor") as mock_gemini:
            extractor = PrincipleExtractor()
        
        # Assert
        assert extractor.system_prompt is not None
        assert len(extractor.system_prompt) > 0

    def test_gemini_extractor_loads_validation_prompt(self):
        """Should load validation system prompt in GeminiExtractor."""
        # Arrange & Act
        with patch("src.models.gemini.genai.configure"), \
             patch("src.models.gemini.genai.GenerativeModel"):
            with patch("src.models.gemini.GEMINI_API_KEY", "test-key"):
                extractor = GeminiExtractor()
        
        # Assert
        assert hasattr(extractor, 'validation_system_prompt')
        assert extractor.validation_system_prompt is not None
        assert len(extractor.validation_system_prompt) > 0

    def test_claude_validator_loads_validation_prompt(self):
        """Should load validation system prompt in ClaudeValidator."""
        # Arrange & Act
        with patch("src.models.claude.ANTHROPIC_API_KEY", "test-key"):
            validator = ClaudeValidator()
        
        # Assert
        assert hasattr(validator, 'system_prompt')
        assert validator.system_prompt is not None
        assert len(validator.system_prompt) > 0


class TestExtractionPromptStructure:
    """Tests for extraction prompt structure and constraints."""

    def test_extraction_system_prompt_has_json_only_instruction(self):
        """Should explicitly instruct JSON-only output with no markdown."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        # Check for multiple mentions of JSON-only
        json_mentions = prompt_content.lower().count("json")
        assert json_mentions >= 3, "Prompt should emphasize JSON format multiple times"
        
        # Check for explicit "no markdown" instructions
        assert any(phrase in prompt_content.lower() for phrase in [
            "no markdown",
            "do not wrap",
            "no code fences"
        ]), "Should explicitly forbid markdown wrapping"

    def test_extraction_system_prompt_has_field_constraints(self):
        """Should specify field-level constraints for all required fields."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert - Check for key field constraints
        assert "principle_id" in prompt_content.lower()
        assert "50" in prompt_content or "definition" in prompt_content.lower()
        assert "triggers" in prompt_content.lower()
        assert "signals" in prompt_content.lower()

    def test_extraction_system_prompt_has_negative_instructions(self):
        """Should include explicit 'What NOT to Do' section."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        assert any(phrase in prompt_content for phrase in [
            "What NOT to Do",
            "What not to do",
            "NOT to Do"
        ]), "Should have negative instructions section"

    def test_extraction_system_prompt_has_quality_checks(self):
        """Should include internal quality checks checklist."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        assert "Quality Checks" in prompt_content or "quality checks" in prompt_content.lower()

    def test_extraction_user_prompt_has_template_variables(self):
        """Should contain all expected template variables."""
        # Arrange
        prompt_path = PROMPTS_DIR / "extraction_user.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        required_vars = ["{book}", "{author}", "{chapter_info}", "{page_range}", "{chapter_text}"]
        for var in required_vars:
            assert var in prompt_content, f"Should contain template variable {var}"


class TestValidationPromptStructure:
    """Tests for validation prompt structure and schema."""

    def test_validation_system_prompt_has_output_schema(self):
        """Should specify exact validation output schema."""
        # Arrange
        prompt_path = PROMPTS_DIR / "validation_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        required_fields = [
            "principle_id",
            "definition_verified",
            "mechanism_grounded",
            "page_plausible",
            "triggers_signals_realistic",
            "overall_valid",
            "issues",
            "confidence",
            "suggestions"
        ]
        for field in required_fields:
            assert field in prompt_content, f"Should specify {field} in output schema"

    def test_validation_system_prompt_has_confidence_calculation(self):
        """Should explain how to calculate confidence scores."""
        # Arrange
        prompt_path = PROMPTS_DIR / "validation_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        assert "confidence" in prompt_content.lower()
        assert any(phrase in prompt_content.lower() for phrase in [
            "calculation",
            "0.0",
            "1.0"
        ])

    def test_validation_system_prompt_has_json_only_instruction(self):
        """Should explicitly instruct JSON-only output."""
        # Arrange
        prompt_path = PROMPTS_DIR / "validation_system.txt"
        prompt_content = prompt_path.read_text()
        
        # Assert
        assert "JSON" in prompt_content.upper()
        assert any(phrase in prompt_content.lower() for phrase in [
            "no markdown",
            "json only",
            "no code fences"
        ])


class TestPromptDrivenValidation:
    """Tests for prompt-driven validation outputs."""

    def test_validation_prompt_produces_correct_schema_claude(self):
        """Claude validator should return all required fields from validation prompt."""
        # Arrange
        with patch("src.models.claude.ANTHROPIC_API_KEY", "test-key"):
            validator = ClaudeValidator()
        
        principle = Principle(
            principle_id="test_principle_01",
            name="Test Principle",
            source=Source(book="Test Book", author="Test Author", chapter=1, page=10),
            definition="This is a test definition that is long enough to meet the minimum requirements for validation.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="This is a test intervention that is long enough.",
            example_response="This is a test example response.",
            mechanism="This is a test mechanism explanation that is long enough.",
        )
        
        # Mock Claude API response with correct schema
        mock_response = {
            "principle_id": "test_principle_01",
            "definition_verified": True,
            "mechanism_grounded": True,
            "page_plausible": True,
            "triggers_signals_realistic": True,
            "overall_valid": True,
            "issues": [],
            "confidence": 0.9,
            "suggestions": []
        }
        
        # Act
        with patch.object(validator.client.messages, 'create') as mock_create:
            mock_message = MagicMock()
            mock_message.content = [MagicMock(text=json.dumps(mock_response))]
            mock_create.return_value = mock_message
            
            result = validator.validate_principle(principle, "Test source text")
        
        # Assert
        required_fields = [
            "principle_id",
            "definition_verified",
            "mechanism_grounded",
            "page_plausible",
            "triggers_signals_realistic",
            "overall_valid",
            "issues",
            "confidence",
            "suggestions"
        ]
        for field in required_fields:
            assert field in result, f"Result should contain {field}"

    def test_validation_prompt_produces_correct_schema_gemini(self):
        """Gemini validator should return all required fields from validation prompt."""
        # Arrange
        with patch("src.models.gemini.genai.configure"), \
             patch("src.models.gemini.genai.GenerativeModel"):
            with patch("src.models.gemini.GEMINI_API_KEY", "test-key"):
                extractor = GeminiExtractor()
        
        principle = Principle(
            principle_id="test_principle_01",
            name="Test Principle",
            source=Source(book="Test Book", author="Test Author", chapter=1, page=10),
            definition="This is a test definition that is long enough to meet the minimum requirements for validation.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="This is a test intervention that is long enough.",
            example_response="This is a test example response.",
            mechanism="This is a test mechanism explanation that is long enough.",
        )
        
        # Mock Gemini API response with correct schema
        mock_response_text = json.dumps({
            "principle_id": "test_principle_01",
            "definition_verified": True,
            "mechanism_grounded": True,
            "page_plausible": True,
            "triggers_signals_realistic": True,
            "overall_valid": True,
            "issues": [],
            "confidence": 0.9,
            "suggestions": []
        })
        
        # Act
        with patch.object(extractor.model, 'generate_content') as mock_generate:
            mock_response = MagicMock()
            mock_response.text = mock_response_text
            mock_generate.return_value = mock_response
            
            result = extractor.validate_principle(principle, "Test source text")
        
        # Assert
        required_fields = [
            "principle_id",
            "definition_verified",
            "mechanism_grounded",
            "page_plausible",
            "triggers_signals_realistic",
            "overall_valid",
            "issues",
            "confidence",
            "suggestions"
        ]
        for field in required_fields:
            assert field in result, f"Result should contain {field}"
            # Verify types
            if field in ["definition_verified", "mechanism_grounded", "page_plausible", 
                        "triggers_signals_realistic", "overall_valid"]:
                assert isinstance(result[field], bool), f"{field} should be boolean"
            elif field == "confidence":
                assert isinstance(result[field], (int, float)), f"{field} should be numeric"
                assert 0.0 <= result[field] <= 1.0, f"{field} should be between 0 and 1"
            elif field in ["issues", "suggestions"]:
                assert isinstance(result[field], list), f"{field} should be a list"

    def test_validation_error_response_has_all_fields(self):
        """Validation error responses should include all required fields."""
        # Arrange
        with patch("src.models.claude.ANTHROPIC_API_KEY", "test-key"):
            validator = ClaudeValidator()
        
        principle = Principle(
            principle_id="test_principle_01",
            name="Test Principle",
            source=Source(book="Test Book", author="Test Author", chapter=1, page=10),
            definition="This is a test definition that is long enough to meet the minimum requirements for validation.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="This is a test intervention that is long enough.",
            example_response="This is a test example response.",
            mechanism="This is a test mechanism explanation that is long enough.",
        )
        
        # Simulate JSON parse error
        with patch.object(validator.client.messages, 'create') as mock_create:
            mock_create.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
            
            result = validator.validate_principle(principle, "Test source text")
        
        # Assert - Error response should still have all fields
        required_fields = [
            "principle_id",
            "definition_verified",
            "mechanism_grounded",
            "page_plausible",
            "triggers_signals_realistic",
            "overall_valid",
            "issues",
            "confidence",
            "suggestions"
        ]
        for field in required_fields:
            assert field in result, f"Error response should contain {field}"
        
        # Verify error response indicates failure
        assert result["overall_valid"] is False
        assert result["confidence"] == 0.0
        assert len(result["issues"]) > 0


class TestPromptEdgeCases:
    """Tests for edge case handling with prompts."""

    def test_extraction_with_empty_chapter_returns_empty_array(self):
        """Extraction prompt should handle empty chapter text and return empty array."""
        # Arrange
        with patch("src.extractor.GeminiExtractor") as mock_gemini:
            extractor = PrincipleExtractor()
            mock_model = MagicMock()
            mock_model.extract_principles = Mock(return_value=[])
            extractor.model = mock_model
        
        from src.schemas.principle import ChapterChunk
        empty_chunk = ChapterChunk(
            book_id="test",
            chapter_number=1,
            chapter_title="Empty Chapter",
            start_page=1,
            end_page=5,
            text="",  # Empty text
        )
        
        # Act
        result = extractor.extract_from_chunk(empty_chunk, "test")
        
        # Assert
        assert len(result.principles) == 0
        assert isinstance(result.principles, list)

    def test_validation_with_missing_source_text(self):
        """Validation prompt should handle missing source text gracefully."""
        # Arrange
        with patch("src.models.claude.ANTHROPIC_API_KEY", "test-key"):
            validator = ClaudeValidator()
        
        principle = Principle(
            principle_id="test_principle_01",
            name="Test Principle",
            source=Source(book="Test Book", author="Test Author", chapter=1, page=10),
            definition="This is a test definition that is long enough to meet the minimum requirements for validation.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="This is a test intervention that is long enough.",
            example_response="This is a test example response.",
            mechanism="This is a test mechanism explanation that is long enough.",
        )
        
        # Mock response indicating missing source text
        mock_response = {
            "principle_id": "test_principle_01",
            "definition_verified": False,
            "mechanism_grounded": False,
            "page_plausible": False,
            "triggers_signals_realistic": True,
            "overall_valid": False,
            "issues": ["Source text not provided"],
            "confidence": 0.0,
            "suggestions": []
        }
        
        # Act
        with patch.object(validator.client.messages, 'create') as mock_create:
            mock_message = MagicMock()
            mock_message.content = [MagicMock(text=json.dumps(mock_response))]
            mock_create.return_value = mock_message
            
            result = validator.validate_principle(principle, "")  # Empty source text
        
        # Assert
        assert result["overall_valid"] is False
        assert result["confidence"] == 0.0
        assert "issues" in result


class TestPromptBackwardCompatibility:
    """Tests for backward compatibility of prompt upgrades."""

    def test_extraction_prompt_compatible_with_existing_validators(self):
        """Extraction prompt output should work with existing Pydantic validators."""
        # Arrange
        # Simulate model output that would come from upgraded prompt
        mock_principle_json = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {
                "book": "Influence: The Psychology of Persuasion",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
                "page_range": "10-15"
            },
            "definition": "People feel obligated to return favors, which increases compliance when a gift or concession is offered first.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["I need to think about it", "Let me check with my team", "This seems expensive"],
            "intervention": "Offer a small concession or favor before making a request to activate reciprocity.",
            "example_response": "If you can share your timeline, I can include a tailored benchmark analysis.",
            "mechanism": "Social norms of reciprocity create psychological pressure to return favors.",
            "counter_indicators": [],
            "related_principles": []
        }
        
        # Act - Validate against existing schema
        principle = Principle.model_validate(mock_principle_json)
        
        # Assert
        assert principle.principle_id == "cialdini_reciprocity_01"
        assert len(principle.triggers) >= 2
        assert len(principle.signals) >= 3

    def test_validation_prompt_output_compatible_with_existing_validator(self):
        """Validation prompt output should work with existing validator logic."""
        # Arrange
        from src.validator import PrincipleValidator
        
        validator = PrincipleValidator(validator_model=None)
        
        principle = Principle(
            principle_id="test_principle_01",
            name="Test Principle",
            source=Source(book="Test Book", author="Test Author", chapter=1, page=10),
            definition="This is a test definition that is long enough to meet the minimum requirements for validation.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="This is a test intervention that is long enough.",
            example_response="This is a test example response.",
            mechanism="This is a test mechanism explanation that is long enough.",
        )
        
        # Validation result format that matches upgraded prompt schema
        validation_result = {
            "principle_id": "test_principle_01",
            "definition_verified": True,
            "mechanism_grounded": True,
            "page_plausible": True,
            "triggers_signals_realistic": True,
            "overall_valid": True,
            "issues": [],
            "confidence": 0.9,
            "suggestions": []
        }
        
        # Act - Use with existing validator filter logic
        filtered = validator.filter_by_confidence(
            [principle],
            [validation_result],
            threshold=0.7
        )
        
        # Assert
        assert len(filtered) == 1
        assert filtered[0].extraction_confidence == 0.9


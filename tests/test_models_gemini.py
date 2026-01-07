"""Tests for Gemini model wrapper and response parsing.

These tests validate JSON parsing from messy LLM responses, retry logic,
and error handling for API interactions.
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock

from src.models.gemini import (
    validate_gemini_response,
    validate_principle_item,
    GeminiExtractor,
)
from src.schemas.principle import Principle


class TestValidateGeminiResponse:
    """Tests for parsing JSON from Gemini API responses."""

    def test_parses_clean_json_array(self):
        """Should extract JSON array from clean, well-formed response."""
        # Arrange
        sample_principle = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession before making a request.",
            "example_response": "If you share your timeline, I can include a benchmark analysis.",
            "mechanism": "Social norms create psychological pressure to return favors.",
        }
        clean_json = json.dumps([sample_principle])

        # Act
        parsed, errors = validate_gemini_response(clean_json)

        # Assert
        assert parsed is not None
        assert isinstance(parsed, list)
        assert len(parsed) == 1
        assert len(errors) == 0

    def test_removes_markdown_code_fences(self):
        """Should extract JSON from response wrapped in markdown code fences."""
        # Arrange
        sample_principle = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession before making a request.",
            "example_response": "If you share your timeline, I can include a benchmark analysis.",
            "mechanism": "Social norms create psychological pressure to return favors.",
        }
        wrapped_response = f"```json\n{json.dumps([sample_principle])}\n```"

        # Act
        parsed, errors = validate_gemini_response(wrapped_response)

        # Assert
        assert parsed is not None
        assert isinstance(parsed, list)
        assert len(parsed) == 1

    def test_removes_leading_explanatory_text(self):
        """Should extract JSON from response with leading explanatory text."""
        # Arrange
        sample_principle = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession before making a request.",
            "example_response": "If you share your timeline, I can include a benchmark analysis.",
            "mechanism": "Social norms create psychological pressure to return favors.",
        }
        response_with_preamble = f"Here are the principles I found:\n{json.dumps([sample_principle])}"

        # Act
        parsed, errors = validate_gemini_response(response_with_preamble)

        # Assert
        assert parsed is not None
        assert isinstance(parsed, list)
        assert len(parsed) == 1
        assert len(errors) > 0  # Should note that text was removed

    def test_removes_trailing_notes_and_comments(self):
        """Should extract JSON from response with trailing explanatory text."""
        # Arrange
        sample_principle = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession before making a request.",
            "example_response": "If you share your timeline, I can include a benchmark analysis.",
            "mechanism": "Social norms create psychological pressure to return favors.",
        }
        response_with_trailer = f"{json.dumps([sample_principle])}\n\nNote: These principles are based on the chapter content."

        # Act
        parsed, errors = validate_gemini_response(response_with_trailer)

        # Assert
        assert parsed is not None
        assert isinstance(parsed, list)
        assert len(parsed) == 1

    def test_extracts_principles_from_wrapped_dict_format(self):
        """Should extract principles array from response wrapped in dict with 'principles' key."""
        # Arrange
        sample_principle = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession before making a request.",
            "example_response": "If you share your timeline, I can include a benchmark analysis.",
            "mechanism": "Social norms create psychological pressure to return favors.",
        }
        wrapped_format = json.dumps({"principles": [sample_principle]})

        # Act
        parsed, errors = validate_gemini_response(wrapped_format)

        # Assert
        assert parsed is not None
        assert isinstance(parsed, list)
        assert len(parsed) == 1

    def test_handles_empty_array_response(self):
        """Should return empty list when response contains an empty JSON array."""
        # Arrange
        empty_response = "[]"

        # Act
        parsed, errors = validate_gemini_response(empty_response)

        # Assert
        assert parsed == []
        assert isinstance(parsed, list)

    def test_handles_null_principles_field(self):
        """Should return empty list when response has null principles field."""
        # Arrange
        null_principles = json.dumps({"principles": None})

        # Act
        parsed, errors = validate_gemini_response(null_principles)

        # Assert
        assert parsed == []
        assert len(errors) > 0

    def test_returns_none_for_invalid_json(self):
        """Should return None when response contains invalid JSON that cannot be parsed."""
        # Arrange
        invalid_json = '[{"principle_id": "test", "incomplete": '

        # Act
        parsed, errors = validate_gemini_response(invalid_json)

        # Assert
        assert parsed is None
        assert len(errors) > 0

    def test_handles_empty_or_whitespace_response(self):
        """Should return None when response is empty or contains only whitespace."""
        # Arrange
        empty_response = "   \n\n   "

        # Act
        parsed, errors = validate_gemini_response(empty_response)

        # Assert
        assert parsed is None
        assert len(errors) > 0

    def test_extracts_single_principle_wrapped_as_dict(self):
        """Should convert single principle dict to list when response is a single principle object."""
        # Arrange
        single_principle = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession before making a request.",
            "example_response": "If you share your timeline, I can include a benchmark analysis.",
            "mechanism": "Social norms create psychological pressure to return favors.",
        }
        single_dict_response = json.dumps(single_principle)

        # Act
        parsed, errors = validate_gemini_response(single_dict_response)

        # Assert
        assert parsed is not None
        assert isinstance(parsed, list)
        assert len(parsed) == 1


class TestValidatePrincipleItem:
    """Tests for validating individual principle items from parsed JSON."""

    def test_validates_correct_principle_item(self):
        """Should validate and return Principle object for valid principle data."""
        # Arrange
        valid_item = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "People feel obligated to return favors, which increases compliance when a gift or concession is offered first.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "Offer a small concession or favor before making a request to activate reciprocity.",
            "example_response": "If you can share your timeline, I can include a tailored benchmark analysis.",
            "mechanism": "Social norms of reciprocity create psychological pressure to return favors.",
        }

        # Act
        principle, errors = validate_principle_item(valid_item)

        # Assert
        assert principle is not None
        assert isinstance(principle, Principle)
        assert principle.principle_id == "cialdini_reciprocity_01"
        assert len(errors) == 0

    def test_rejects_non_dict_item(self):
        """Should return None when item is not a dictionary."""
        # Arrange
        non_dict_item = ["not", "a", "dict"]

        # Act
        principle, errors = validate_principle_item(non_dict_item)

        # Assert
        assert principle is None
        assert len(errors) > 0

    def test_rejects_item_with_missing_required_fields(self):
        """Should return None when item is missing required fields."""
        # Arrange
        incomplete_item = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            # Missing required fields like source, definition, etc.
        }

        # Act
        principle, errors = validate_principle_item(incomplete_item)

        # Assert
        assert principle is None
        assert len(errors) > 0

    def test_rejects_item_with_invalid_field_values(self):
        """Should return None when item has invalid field values that fail schema validation."""
        # Arrange
        invalid_item = {
            "principle_id": "invalid-format",  # Invalid format
            "name": "Reciprocity",
            "source": {"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            "definition": "Too short",  # Less than 50 characters
            "triggers": ["price_objection"],  # Only 1 trigger, need 2+
            "signals": ["Signal 1"],  # Only 1 signal, need 3+
            "intervention": "Short",  # Too short
            "example_response": "Short",  # Too short
            "mechanism": "Short",  # Too short
        }

        # Act
        principle, errors = validate_principle_item(invalid_item)

        # Assert
        assert principle is None
        assert len(errors) > 0


class TestGeminiExtractorRetryLogic:
    """Tests for retry decision logic in GeminiExtractor."""

    def test_should_retry_on_rate_limit_error(self):
        """Should indicate retry is needed for rate limit (429) errors."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        rate_limit_error = Exception("429 rate limit exceeded")

        # Act
        should_retry = extractor._should_retry(rate_limit_error)

        # Assert
        assert should_retry is True

    def test_should_retry_on_server_error(self):
        """Should indicate retry is needed for server errors (5xx)."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        server_error = Exception("500 internal server error")

        # Act
        should_retry = extractor._should_retry(server_error)

        # Assert
        assert should_retry is True

    def test_should_retry_on_timeout_error(self):
        """Should indicate retry is needed for timeout errors."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        timeout_error = Exception("timeout while reading response")

        # Act
        should_retry = extractor._should_retry(timeout_error)

        # Assert
        assert should_retry is True

    def test_should_not_retry_on_bad_request_error(self):
        """Should indicate retry is not needed for bad request (400) errors."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        bad_request_error = Exception("400 bad request")

        # Act
        should_retry = extractor._should_retry(bad_request_error)

        # Assert
        assert should_retry is False

    def test_should_not_retry_on_unauthorized_error(self):
        """Should indicate retry is not needed for unauthorized (401) errors."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        unauthorized_error = Exception("401 unauthorized")

        # Act
        should_retry = extractor._should_retry(unauthorized_error)

        # Assert
        assert should_retry is False

    def test_should_not_retry_on_content_filtered_error(self):
        """Should indicate retry is not needed for content filtered/safety errors."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        filtered_error = Exception("content filtered by safety settings")

        # Act
        should_retry = extractor._should_retry(filtered_error)

        # Assert
        assert should_retry is False

    def test_should_retry_on_connection_error(self):
        """Should indicate retry is needed for connection/network errors."""
        # Arrange
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        connection_error = Exception("connection refused")

        # Act
        should_retry = extractor._should_retry(connection_error)

        # Assert
        assert should_retry is True


class TestGeminiExtractorCheckpointing:
    """Tests for checkpoint save/load helpers."""

    def test_load_checkpoint_returns_none_when_missing(self, tmp_path, monkeypatch):
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        monkeypatch.setattr("src.models.gemini.PRINCIPLES_DIR", tmp_path / "principles")

        assert extractor.load_checkpoint("missing_book", 1) is None

    def test_save_and_load_checkpoint_round_trip(self, tmp_path, monkeypatch):
        extractor = GeminiExtractor.__new__(GeminiExtractor)
        monkeypatch.setattr("src.models.gemini.PRINCIPLES_DIR", tmp_path / "principles")

        principle = Principle(
            principle_id="cialdini_reciprocity_01",
            name="Reciprocity",
            source={"book": "Influence", "author": "Robert Cialdini", "chapter": 1, "page": 10},
            definition="People feel obligated to return favors, which increases compliance when a gift or concession is offered first.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="Offer a small concession before making a request.",
            example_response="If you share your timeline, I can include analysis.",
            mechanism="Social norms create pressure to return favors.",
        )

        extractor.save_checkpoint("test_book", 1, [principle])

        loaded = extractor.load_checkpoint("test_book", 1)

        assert loaded is not None
        assert len(loaded) == 1
        assert loaded[0].principle_id == "cialdini_reciprocity_01"

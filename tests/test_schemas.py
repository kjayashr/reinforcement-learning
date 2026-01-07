"""Tests for Pydantic schema validation and data models.

These tests validate that principle data structures enforce correct formats,
reject invalid data, and handle edge cases appropriately.
"""

import pytest
from pydantic import ValidationError

from src.schemas.principle import (
    Principle,
    Source,
    ChapterChunk,
    ExtractionResult,
    TriggerType,
)


class TestSourceSchema:
    """Tests for Source schema validation."""

    def test_source_accepts_valid_citation_data(self):
        """Source schema should accept valid book citation information."""
        # Arrange
        valid_source_data = {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": 1,
            "page": 10,
            "page_range": "10-11",
        }

        # Act
        source = Source(**valid_source_data)

        # Assert
        assert source.book == "Influence"
        assert source.author == "Robert Cialdini"
        assert source.chapter == 1
        assert source.page == 10
        assert source.page_range == "10-11"

    def test_source_accepts_string_chapter_number(self):
        """Source schema should accept string chapter numbers for non-numeric chapters."""
        # Arrange
        source_data = {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": "Introduction",
            "page": 5,
        }

        # Act
        source = Source(**source_data)

        # Assert
        assert source.chapter == "Introduction"

    def test_source_rejects_invalid_page_range_format(self):
        """Source schema should reject page ranges not in start-end format."""
        # Arrange
        invalid_source_data = {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": 1,
            "page": 10,
            "page_range": "10 to 11",  # Invalid format
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Source(**invalid_source_data)

        assert "page_range" in str(exc_info.value)

    def test_source_rejects_zero_page_number(self):
        """Source schema should reject page numbers less than 1."""
        # Arrange
        invalid_source_data = {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": 1,
            "page": 0,  # Invalid: must be >= 1
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Source(**invalid_source_data)

        assert "page" in str(exc_info.value)

    def test_source_accepts_page_range_with_hyphen(self):
        """Source schema should accept properly formatted page ranges."""
        # Arrange
        source_data = {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": 1,
            "page": 10,
            "page_range": "10-15",
        }

        # Act
        source = Source(**source_data)

        # Assert
        assert source.page_range == "10-15"

    def test_source_allows_none_for_optional_page_range(self):
        """Source schema should allow None for optional page_range field."""
        # Arrange
        source_data = {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": 1,
            "page": 10,
            "page_range": None,
        }

        # Act
        source = Source(**source_data)

        # Assert
        assert source.page_range is None


class TestPrincipleSchema:
    """Tests for Principle schema validation."""

    def test_principle_accepts_valid_complete_data(self):
        """Principle schema should accept all required fields with valid values."""
        # Arrange
        valid_principle_data = {
            "principle_id": "cialdini_reciprocity_01",
            "name": "Reciprocity",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "People feel obligated to return favors, which increases compliance when a gift or concession is offered first.",
            "triggers": ["price_objection", "stalling"],
            "signals": [
                "That seems expensive",
                "We are not ready",
                "Can you do better on price?",
            ],
            "intervention": "Offer a small concession or favor before making a request to activate reciprocity.",
            "example_response": "If you can share your timeline, I can include a tailored benchmark analysis for your team.",
            "mechanism": "Social norms of reciprocity create psychological pressure to return favors, increasing compliance.",
            "counter_indicators": [],
            "related_principles": [],
        }

        # Act
        principle = Principle(**valid_principle_data)

        # Assert
        assert principle.principle_id == "cialdini_reciprocity_01"
        assert principle.name == "Reciprocity"
        assert len(principle.triggers) == 2
        assert len(principle.signals) == 3

    def test_principle_rejects_invalid_principle_id_format(self):
        """Principle schema should reject principle IDs not matching the required pattern."""
        # Arrange
        invalid_data = {
            "principle_id": "invalid-format",  # Should be: authorname_concept_number
            "name": "Test Principle",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "principle_id" in str(exc_info.value)

    def test_principle_rejects_definition_shorter_than_minimum_length(self):
        """Principle schema should reject definitions shorter than 50 characters."""
        # Arrange
        invalid_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "Too short",  # Less than 50 characters
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "definition" in str(exc_info.value)

    def test_principle_rejects_too_few_triggers(self):
        """Principle schema should reject principles with fewer than 2 triggers."""
        # Arrange
        invalid_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection"],  # Only 1 trigger, need at least 2
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "triggers" in str(exc_info.value)

    def test_principle_rejects_too_few_signals(self):
        """Principle schema should reject principles with fewer than 3 signals."""
        # Arrange
        invalid_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2"],  # Only 2 signals, need at least 3
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "signals" in str(exc_info.value)

    def test_principle_rejects_too_many_signals(self):
        """Principle schema should reject principles with more than 7 signals."""
        # Arrange
        invalid_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": [
                "Signal 1",
                "Signal 2",
                "Signal 3",
                "Signal 4",
                "Signal 5",
                "Signal 6",
                "Signal 7",
                "Signal 8",  # Exceeds maximum of 7
            ],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "signals" in str(exc_info.value)

    def test_principle_accepts_default_empty_lists_for_optional_fields(self):
        """Principle schema should default to empty lists for counter_indicators and related_principles."""
        # Arrange
        principle_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
            # counter_indicators and related_principles omitted
        }

        # Act
        principle = Principle(**principle_data)

        # Assert
        assert principle.counter_indicators == []
        assert principle.related_principles == []

    def test_principle_accepts_valid_confidence_score(self):
        """Principle schema should accept confidence scores between 0.0 and 1.0."""
        # Arrange
        principle_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
            "extraction_confidence": 0.85,
        }

        # Act
        principle = Principle(**principle_data)

        # Assert
        assert principle.extraction_confidence == 0.85

    def test_principle_rejects_confidence_score_above_one(self):
        """Principle schema should reject confidence scores greater than 1.0."""
        # Arrange
        invalid_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
            "extraction_confidence": 1.5,  # Invalid: exceeds maximum
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "extraction_confidence" in str(exc_info.value)

    def test_principle_rejects_confidence_score_below_zero(self):
        """Principle schema should reject confidence scores less than 0.0."""
        # Arrange
        invalid_data = {
            "principle_id": "cialdini_test_01",
            "name": "Test",
            "source": {
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            "definition": "A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            "triggers": ["price_objection", "stalling"],
            "signals": ["Signal 1", "Signal 2", "Signal 3"],
            "intervention": "A test intervention that is at least 30 characters long.",
            "example_response": "An example response that is at least 20 characters.",
            "mechanism": "A mechanism explanation that is at least 30 characters long.",
            "extraction_confidence": -0.1,  # Invalid: below minimum
        }

        # Act & Assert
        with pytest.raises(ValidationError) as exc_info:
            Principle(**invalid_data)

        assert "extraction_confidence" in str(exc_info.value)


class TestChapterChunkSchema:
    """Tests for ChapterChunk schema validation."""

    def test_chapter_chunk_accepts_valid_data(self):
        """ChapterChunk schema should accept valid chapter data with all required fields."""
        # Arrange
        chunk_data = {
            "book_id": "cialdini",
            "chapter_number": 1,
            "chapter_title": "Weapons of Influence",
            "start_page": 10,
            "end_page": 25,
            "text": "This is the chapter text content that spans multiple pages.",
        }

        # Act
        chunk = ChapterChunk(**chunk_data)

        # Assert
        assert chunk.book_id == "cialdini"
        assert chunk.chapter_number == 1
        assert chunk.start_page == 10
        assert chunk.end_page == 25
        assert chunk.is_excluded is False  # Default value

    def test_chapter_chunk_accepts_string_chapter_number(self):
        """ChapterChunk schema should accept string chapter numbers for special sections."""
        # Arrange
        chunk_data = {
            "book_id": "cialdini",
            "chapter_number": "front_matter",
            "chapter_title": "Introduction",
            "start_page": 1,
            "end_page": 5,
            "text": "Introduction text content.",
        }

        # Act
        chunk = ChapterChunk(**chunk_data)

        # Assert
        assert chunk.chapter_number == "front_matter"

    def test_chapter_chunk_defaults_is_excluded_to_false(self):
        """ChapterChunk schema should default is_excluded to False when not specified."""
        # Arrange
        chunk_data = {
            "book_id": "cialdini",
            "chapter_number": 1,
            "chapter_title": "Test Chapter",
            "start_page": 10,
            "end_page": 15,
            "text": "Chapter text.",
        }

        # Act
        chunk = ChapterChunk(**chunk_data)

        # Assert
        assert chunk.is_excluded is False

    def test_chapter_chunk_stores_overlap_information(self):
        """ChapterChunk schema should store overlap page counts for boundary handling."""
        # Arrange
        chunk_data = {
            "book_id": "cialdini",
            "chapter_number": 1,
            "chapter_title": "Test Chapter",
            "start_page": 10,
            "end_page": 15,
            "text": "Chapter text.",
            "overlap_pages_start": 2,
            "overlap_pages_end": 1,
        }

        # Act
        chunk = ChapterChunk(**chunk_data)

        # Assert
        assert chunk.overlap_pages_start == 2
        assert chunk.overlap_pages_end == 1


class TestExtractionResultSchema:
    """Tests for ExtractionResult schema validation."""

    def test_extraction_result_accepts_valid_complete_data(self):
        """ExtractionResult schema should accept complete extraction results with principles."""
        # Arrange
        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Test Chapter",
            start_page=10,
            end_page=15,
            text="Chapter text.",
        )
        principle = Principle(
            principle_id="cialdini_test_01",
            name="Test Principle",
            source={
                "book": "Influence",
                "author": "Robert Cialdini",
                "chapter": 1,
                "page": 10,
            },
            definition="A test definition that is long enough to meet the minimum length requirement of 50 characters.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="A test intervention that is at least 30 characters long.",
            example_response="An example response that is at least 20 characters.",
            mechanism="A mechanism explanation that is at least 30 characters long.",
        )
        result_data = {
            "chunk": chunk,
            "principles": [principle],
            "skipped_concepts": [],
            "model_used": "gemini-2.0-flash-exp",
            "timestamp": "2024-01-01T12:00:00",
        }

        # Act
        result = ExtractionResult(**result_data)

        # Assert
        assert len(result.principles) == 1
        assert result.model_used == "gemini-2.0-flash-exp"
        assert result.timestamp == "2024-01-01T12:00:00"

    def test_extraction_result_defaults_skipped_concepts_to_empty_list(self):
        """ExtractionResult schema should default skipped_concepts to empty list when not specified."""
        # Arrange
        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Test Chapter",
            start_page=10,
            end_page=15,
            text="Chapter text.",
        )
        result_data = {
            "chunk": chunk,
            "principles": [],
            "model_used": "gemini-2.0-flash-exp",
            "timestamp": "2024-01-01T12:00:00",
            # skipped_concepts omitted
        }

        # Act
        result = ExtractionResult(**result_data)

        # Assert
        assert result.skipped_concepts == []

    def test_extraction_result_accepts_empty_principles_list(self):
        """ExtractionResult schema should accept results with no extracted principles."""
        # Arrange
        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Test Chapter",
            start_page=10,
            end_page=15,
            text="Chapter text.",
        )
        result_data = {
            "chunk": chunk,
            "principles": [],  # No principles extracted
            "model_used": "dry-run",
            "timestamp": "2024-01-01T12:00:00",
        }

        # Act
        result = ExtractionResult(**result_data)

        # Assert
        assert len(result.principles) == 0
        assert result.model_used == "dry-run"


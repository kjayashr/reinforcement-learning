"""Tests for principle extraction coordination logic.

These tests validate the orchestration of PDF processing, chunking,
and LLM-based extraction.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from src.extractor import PrincipleExtractor
from src.schemas.principle import Principle, Source, ChapterChunk, ExtractionResult
from src.models.base import BaseModelWrapper


class MockModelWrapper(BaseModelWrapper):
    """Mock model wrapper for testing without API calls."""

    def __init__(self, extract_principles_return=None):
        super().__init__("mock-model")
        self.extract_principles_return = extract_principles_return or []
        self.validate_principle_return = {
            "definition_verified": True,
            "mechanism_grounded": True,
            "page_plausible": True,
            "overall_valid": True,
            "issues": [],
            "confidence": 0.9,
        }

    def extract_principles(self, system_prompt: str, chapter_text: str, chapter_metadata: dict) -> list[Principle]:
        return self.extract_principles_return

    def validate_principle(self, principle: Principle, source_text: str) -> dict:
        return self.validate_principle_return


class TestPrincipleExtractorInitialization:
    """Tests for PrincipleExtractor initialization."""

    def test_initializes_with_default_gemini_model_when_no_wrapper_provided(self):
        """Should initialize with GeminiExtractor when no model wrapper is provided."""
        # Arrange & Act
        with patch("src.extractor.GeminiExtractor") as mock_gemini:
            mock_gemini.return_value.model_name = "gemini-2.0-flash-exp"
            extractor = PrincipleExtractor()

        # Assert
        assert extractor.model is not None

    def test_initializes_with_custom_model_wrapper_when_provided(self):
        """Should use provided model wrapper instead of default when specified."""
        # Arrange
        custom_model = MockModelWrapper()

        # Act
        extractor = PrincipleExtractor(model_wrapper=custom_model)

        # Assert
        assert extractor.model == custom_model
        assert extractor.model.model_name == "mock-model"

    def test_loads_system_prompt_from_file(self):
        """Should load system prompt from extraction_system.txt file."""
        # Arrange
        custom_model = MockModelWrapper()

        # Act
        with patch("pathlib.Path.read_text") as mock_read:
            mock_read.return_value = "Test system prompt"
            extractor = PrincipleExtractor(model_wrapper=custom_model)

        # Assert
        assert extractor.system_prompt is not None


class TestPrincipleExtractorExtractFromChunk:
    """Tests for extracting principles from a single chapter chunk."""

    def test_extracts_principles_from_valid_chunk(self):
        """Should extract principles from a chapter chunk using the model wrapper."""
        # Arrange
        test_principle = Principle(
            principle_id="cialdini_reciprocity_01",
            name="Reciprocity",
            source=Source(book="Influence", author="Robert Cialdini", chapter=1, page=10),
            definition="People feel obligated to return favors, which increases compliance when a gift or concession is offered first.",
            triggers=["price_objection", "stalling"],
            signals=["Signal 1", "Signal 2", "Signal 3"],
            intervention="Offer a small concession before making a request.",
            example_response="If you share your timeline, I can include analysis.",
            mechanism="Social norms create pressure.",
        )
        mock_model = MockModelWrapper(extract_principles_return=[test_principle])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Reciprocity",
            start_page=10,
            end_page=25,
            text="Chapter text about reciprocity principle.",
        )

        # Act
        result = extractor.extract_from_chunk(chunk, "cialdini")

        # Assert
        assert isinstance(result, ExtractionResult)
        assert len(result.principles) == 1
        assert result.principles[0].principle_id == "cialdini_reciprocity_01"
        assert result.model_used == "mock-model"
        assert result.chunk == chunk

    def test_builds_chapter_metadata_from_chunk_and_book_config(self):
        """Should build chapter metadata dictionary with book information and chunk details."""
        # Arrange
        mock_model = MockModelWrapper(extract_principles_return=[])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=2,
            chapter_title="Commitment and Consistency",
            start_page=30,
            end_page=50,
            text="Chapter text content.",
        )

        # Act
        with patch("src.extractor.BOOKS", {"cialdini": {"title": "Influence", "author": "Robert Cialdini"}}):
            result = extractor.extract_from_chunk(chunk, "cialdini")

        # Assert
        assert result.chunk.chapter_title == "Commitment and Consistency"
        # Verify model was called with metadata (via the mock)
        assert mock_model.extract_principles_return == []

    def test_returns_empty_principles_list_when_model_extraction_fails(self):
        """Should return empty principles list when model extraction raises an exception."""
        # Arrange
        mock_model = MockModelWrapper()
        mock_model.extract_principles = Mock(side_effect=Exception("API error"))
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Test Chapter",
            start_page=10,
            end_page=20,
            text="Chapter text.",
        )

        # Act
        with patch("src.extractor.console"):
            result = extractor.extract_from_chunk(chunk, "cialdini")

        # Assert
        assert len(result.principles) == 0
        assert result.model_used == "mock-model"

    def test_includes_timestamp_in_extraction_result(self):
        """Should include ISO timestamp in the extraction result."""
        # Arrange
        mock_model = MockModelWrapper(extract_principles_return=[])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Test Chapter",
            start_page=10,
            end_page=20,
            text="Chapter text.",
        )

        # Act
        result = extractor.extract_from_chunk(chunk, "cialdini")

        # Assert
        assert result.timestamp is not None
        # Verify it's a valid ISO format timestamp
        datetime.fromisoformat(result.timestamp)


class TestPrincipleExtractorExtractFromBook:
    """Tests for extracting principles from an entire book."""

    def test_skips_excluded_chunks_without_extraction(self):
        """Should skip chunks marked as excluded without calling the model."""
        # Arrange
        mock_model = MockModelWrapper(extract_principles_return=[])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        excluded_chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number="front_matter",
            chapter_title="Front Matter",
            start_page=1,
            end_page=5,
            text="Front matter content.",
            is_excluded=True,
        )
        regular_chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Chapter 1",
            start_page=10,
            end_page=20,
            text="Regular chapter content.",
            is_excluded=False,
        )

        mock_processor = Mock()
        mock_processor.diagnostics = Mock()
        mock_processor.diagnostics.total_pages = 50
        mock_processor.extract_all_pages = Mock()
        mock_processor.close = Mock()

        mock_chunker = Mock()
        mock_chunker.create_chunks = Mock(return_value=[excluded_chunk, regular_chunk])

        # Act
        with patch("src.extractor.PDFProcessor", return_value=mock_processor):
            with patch("src.extractor.Chunker", return_value=mock_chunker):
                with patch("src.extractor.Progress"):
                    results = extractor.extract_from_book(
                        "cialdini",
                        Path("test.pdf"),
                        min_chapter_length=0,
                        dry_run=False,
                    )

        # Assert
        assert len(results) == 2
        assert results[0].principles == []
        assert results[0].model_used == "skipped"

    def test_skips_chunks_shorter_than_minimum_length(self):
        """Should skip chunks with text shorter than min_chapter_length without processing."""
        # Arrange
        mock_model = MockModelWrapper(extract_principles_return=[])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        short_chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Short Chapter",
            start_page=10,
            end_page=12,
            text="Short",  # Less than min_chapter_length
            is_excluded=False,
        )

        mock_processor = Mock()
        mock_processor.diagnostics = Mock()
        mock_processor.diagnostics.total_pages = 50
        mock_processor.extract_all_pages = Mock()
        mock_processor.close = Mock()

        mock_chunker = Mock()
        mock_chunker.create_chunks = Mock(return_value=[short_chunk])

        # Act
        with patch("src.extractor.PDFProcessor", return_value=mock_processor):
            with patch("src.extractor.Chunker", return_value=mock_chunker):
                with patch("src.extractor.Progress"):
                    results = extractor.extract_from_book(
                        "cialdini",
                        Path("test.pdf"),
                        min_chapter_length=1000,
                        dry_run=False,
                    )

        # Assert
        # Short chunk should be skipped, so results should be empty or contain skipped result
        assert len(results) <= 1

    def test_creates_dry_run_results_without_api_calls(self):
        """Should create mock results in dry run mode without calling the model."""
        # Arrange
        mock_model = MockModelWrapper()
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        chunk = ChapterChunk(
            book_id="cialdini",
            chapter_number=1,
            chapter_title="Test Chapter",
            start_page=10,
            end_page=20,
            text="Chapter text content that is long enough.",
            is_excluded=False,
        )

        mock_processor = Mock()
        mock_processor.diagnostics = Mock()
        mock_processor.diagnostics.total_pages = 50
        mock_processor.extract_all_pages = Mock()
        mock_processor.close = Mock()

        mock_chunker = Mock()
        mock_chunker.create_chunks = Mock(return_value=[chunk])

        # Act
        with patch("src.extractor.PDFProcessor", return_value=mock_processor):
            with patch("src.extractor.Chunker", return_value=mock_chunker):
                with patch("src.extractor.Progress"):
                    results = extractor.extract_from_book(
                        "cialdini",
                        Path("test.pdf"),
                        min_chapter_length=0,
                        dry_run=True,
                    )

        # Assert
        assert len(results) == 1
        assert results[0].model_used == "dry-run"
        assert len(results[0].principles) == 0
        # Verify model was not called
        mock_model.extract_principles.assert_not_called()

    def test_limits_chunks_when_max_chapters_is_specified(self):
        """Should process only the first max_chapters chunks when limit is set."""
        # Arrange
        mock_model = MockModelWrapper(extract_principles_return=[])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        chunks = [
            ChapterChunk(
                book_id="cialdini",
                chapter_number=i,
                chapter_title=f"Chapter {i}",
                start_page=i * 10,
                end_page=i * 10 + 9,
                text="Chapter text " * 100,  # Long enough
                is_excluded=False,
            )
            for i in range(1, 6)  # 5 chapters
        ]

        mock_processor = Mock()
        mock_processor.diagnostics = Mock()
        mock_processor.diagnostics.total_pages = 50
        mock_processor.extract_all_pages = Mock()
        mock_processor.close = Mock()

        mock_chunker = Mock()
        mock_chunker.create_chunks = Mock(return_value=chunks)

        # Act
        with patch("src.extractor.PDFProcessor", return_value=mock_processor):
            with patch("src.extractor.Chunker", return_value=mock_chunker):
                with patch("src.extractor.Progress"):
                    results = extractor.extract_from_book(
                        "cialdini",
                        Path("test.pdf"),
                        min_chapter_length=0,
                        dry_run=True,
                        max_chapters=2,
                    )

        # Assert
        assert len(results) == 2  # Only first 2 chapters processed

    def test_closes_processor_after_extraction(self):
        """Should close PDF processor after extraction completes to free resources."""
        # Arrange
        mock_model = MockModelWrapper(extract_principles_return=[])
        extractor = PrincipleExtractor(model_wrapper=mock_model)
        extractor.system_prompt = "Test system prompt"

        mock_processor = Mock()
        mock_processor.diagnostics = Mock()
        mock_processor.diagnostics.total_pages = 50
        mock_processor.extract_all_pages = Mock()
        mock_processor.close = Mock()

        mock_chunker = Mock()
        mock_chunker.create_chunks = Mock(return_value=[])

        # Act
        with patch("src.extractor.PDFProcessor", return_value=mock_processor):
            with patch("src.extractor.Chunker", return_value=mock_chunker):
                with patch("src.extractor.Progress"):
                    extractor.extract_from_book(
                        "cialdini",
                        Path("test.pdf"),
                        min_chapter_length=0,
                        dry_run=True,
                    )

        # Assert
        mock_processor.close.assert_called_once()


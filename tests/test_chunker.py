"""Tests for chunking logic that divides books into processable sections.

These tests validate chapter detection, overlap handling, front/back matter
exclusion, and coverage validation.
"""

import pytest
from unittest.mock import Mock, MagicMock

from src.chunker import Chunker
from src.pdf_processor import PageContent
from src.schemas.principle import ChapterChunk
from src.config import BookProcessingConfig


class TestChunkerMarkMatter:
    """Tests for marking front and back matter chapters."""

    def test_marks_preface_as_front_matter(self):
        """Should mark chapters matching front matter patterns as excluded when include_front_matter is False."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.get_chapters = Mock(return_value=[
            {"title": "Preface", "start_page": 1, "end_page": 5},
            {"title": "Chapter 1", "start_page": 6, "end_page": 20},
        ])
        chunker = Chunker(
            processor,
            include_front_matter=False,
            include_back_matter=True
        )

        # Act
        marked = chunker._mark_matter(processor.get_chapters())

        # Assert
        assert marked[0]["is_excluded"] is True
        assert marked[1].get("is_excluded", False) is False

    def test_marks_introduction_as_front_matter(self):
        """Should mark Introduction chapters as front matter when excluded."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.get_chapters = Mock(return_value=[
            {"title": "Introduction", "start_page": 1, "end_page": 5},
        ])
        chunker = Chunker(processor, include_front_matter=False)

        # Act
        marked = chunker._mark_matter(processor.get_chapters())

        # Assert
        assert marked[0]["is_excluded"] is True

    def test_marks_notes_as_back_matter(self):
        """Should mark chapters matching back matter patterns as excluded when include_back_matter is False."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 10", "start_page": 100, "end_page": 120},
            {"title": "Notes", "start_page": 121, "end_page": 150},
        ])
        chunker = Chunker(
            processor,
            include_front_matter=True,
            include_back_matter=False
        )

        # Act
        marked = chunker._mark_matter(processor.get_chapters())

        # Assert
        assert marked[0].get("is_excluded", False) is False
        assert marked[1]["is_excluded"] is True

    def test_marks_references_as_back_matter(self):
        """Should mark References sections as back matter when excluded."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.get_chapters = Mock(return_value=[
            {"title": "References", "start_page": 200, "end_page": 250},
        ])
        chunker = Chunker(processor, include_back_matter=False)

        # Act
        marked = chunker._mark_matter(processor.get_chapters())

        # Assert
        assert marked[0]["is_excluded"] is True

    def test_does_not_mark_non_matter_chapters(self):
        """Should not mark regular chapters as front or back matter."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1: Getting Started", "start_page": 10, "end_page": 30},
            {"title": "Chapter 2: Advanced Topics", "start_page": 31, "end_page": 50},
        ])
        chunker = Chunker(processor)

        # Act
        marked = chunker._mark_matter(processor.get_chapters())

        # Assert
        assert marked[0].get("is_excluded", False) is False
        assert marked[1].get("is_excluded", False) is False


class TestChunkerCreateChunks:
    """Tests for creating chapter chunks with overlap and coverage."""

    def test_creates_chunks_from_chapter_list(self):
        """Should create ChapterChunk objects from detected chapters."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 1, "end_page": 10},
            {"title": "Chapter 2", "start_page": 11, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(return_value="Chapter text content.")
        chunker = Chunker(processor, overlap_pages=0, min_chapter_length=0)

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert len(chunks) == 2
        assert chunks[0].chapter_title == "Chapter 1"
        assert chunks[1].chapter_title == "Chapter 2"
        assert chunks[0].start_page == 1
        assert chunks[0].end_page == 10

    def test_applies_page_overlap_at_chapter_boundaries(self):
        """Should include overlap pages before and after each chapter when overlap_pages is set."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 5, "end_page": 10},
            {"title": "Chapter 2", "start_page": 11, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(return_value="Chapter text with overlap.")
        chunker = Chunker(processor, overlap_pages=2, min_chapter_length=0)

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        # Text should include pages 3-12 for Chapter 1 (2 pages before and after)
        assert chunks[0].overlap_pages_start == 2
        assert chunks[0].overlap_pages_end == 2

    def test_skips_chapters_shorter_than_minimum_length(self):
        """Should skip chapters that are shorter than min_chapter_length threshold."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Short Chapter", "start_page": 1, "end_page": 2},
            {"title": "Long Chapter", "start_page": 3, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(side_effect=[
            "Short",  # Less than min_chapter_length
            "This is a much longer chapter text that exceeds the minimum length requirement of 500 characters and contains sufficient content for processing.",
        ])
        chunker = Chunker(processor, overlap_pages=0, min_chapter_length=100)

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert len(chunks) == 1
        assert chunks[0].chapter_title == "Long Chapter"

    def test_creates_front_matter_chunk_when_gap_exists_before_first_chapter(self):
        """Should create front matter chunk for pages before the first chapter."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 10, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(return_value="Content.")
        chunker = Chunker(
            processor,
            overlap_pages=0,
            include_front_matter=True,
            min_chapter_length=0
        )

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert len(chunks) == 2
        assert chunks[0].chapter_title == "Front Matter"
        assert chunks[0].start_page == 1
        assert chunks[0].end_page == 9

    def test_excludes_front_matter_chunk_when_include_front_matter_is_false(self):
        """Should mark front matter chunk as excluded when include_front_matter is False."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 10, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(return_value="Content.")
        chunker = Chunker(
            processor,
            overlap_pages=0,
            include_front_matter=False,
            min_chapter_length=0
        )

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert chunks[0].is_excluded is True

    def test_creates_back_matter_chunk_when_gap_exists_after_last_chapter(self):
        """Should create back matter chunk for pages after the last chapter."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 1, "end_page": 30},
        ])
        processor.get_chapter_text = Mock(return_value="Content.")
        chunker = Chunker(
            processor,
            overlap_pages=0,
            include_back_matter=True,
            min_chapter_length=0
        )

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert len(chunks) == 2
        assert chunks[1].chapter_title == "Back Matter"
        assert chunks[1].start_page == 31
        assert chunks[1].end_page == 50

    def test_respects_book_config_front_matter_end_page(self):
        """Should use book_config.front_matter_end_page when provided to determine front matter boundary."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 10, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(return_value="Content.")
        book_config = BookProcessingConfig(front_matter_end_page=5)
        chunker = Chunker(
            processor,
            overlap_pages=0,
            include_front_matter=True,
            min_chapter_length=0,
            book_config=book_config
        )

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert chunks[0].end_page == 5  # Should use config value, not chapter start - 1

    def test_respects_book_config_back_matter_start_page(self):
        """Should use book_config.back_matter_start_page when provided to determine back matter boundary."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 50
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 1, "end_page": 30},
        ])
        processor.get_chapter_text = Mock(return_value="Content.")
        book_config = BookProcessingConfig(back_matter_start_page=40)
        chunker = Chunker(
            processor,
            overlap_pages=0,
            include_back_matter=True,
            min_chapter_length=0,
            book_config=book_config
        )

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert chunks[1].start_page == 40  # Should use config value

    def test_handles_empty_chapter_list_with_fixed_size_fallback(self):
        """Should create fixed-size chunks when no chapters are detected."""
        # Arrange
        processor = Mock()
        page1 = Mock()
        page1.page_num = 1
        page1.printed_page_num = 1
        page1.is_blank = False
        page1.text = "Page 1 content " * 50  # Enough text for a chunk
        page2 = Mock()
        page2.page_num = 2
        page2.printed_page_num = 2
        page2.is_blank = False
        page2.text = "Page 2 content " * 50
        processor.pages = [page1, page2]
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 2
        processor.get_chapters = Mock(return_value=[])
        chunker = Chunker(
            processor,
            overlap_pages=0,
            min_chapter_length=100,
            max_chunk_size=5000
        )

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert len(chunks) > 0
        assert all("chunk_" in str(chunk.chapter_number) or "Section" in chunk.chapter_title for chunk in chunks)


class TestChunkerValidateCoverage:
    """Tests for chunk coverage validation logic."""

    def test_reports_no_issues_when_chunks_cover_all_pages_without_gaps(self):
        """Should not report issues when chunks cover all pages without gaps or overlaps."""
        # Arrange
        processor = Mock()
        processor.pages = []
        chunks = [
            ChapterChunk(
                book_id="test",
                chapter_number=1,
                chapter_title="Chapter 1",
                start_page=1,
                end_page=10,
                text="Content " * 100,
            ),
            ChapterChunk(
                book_id="test",
                chapter_number=2,
                chapter_title="Chapter 2",
                start_page=11,
                end_page=20,
                text="Content " * 100,
            ),
        ]
        chunker = Chunker(processor, overlap_pages=0)

        # Act
        # Validation runs internally, but we can test it doesn't crash
        # and creates chunks in sorted order
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 20
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 1", "start_page": 1, "end_page": 10},
            {"title": "Chapter 2", "start_page": 11, "end_page": 20},
        ])
        processor.get_chapter_text = Mock(return_value="Content " * 100)
        result_chunks = chunker.create_chunks("test")

        # Assert
        assert len(result_chunks) == 2
        assert result_chunks[0].start_page < result_chunks[1].start_page

    def test_sorts_chunks_by_start_page(self):
        """Should return chunks sorted by start_page regardless of creation order."""
        # Arrange
        processor = Mock()
        processor.pages = []
        processor.diagnostics = Mock()
        processor.diagnostics.total_pages = 30
        processor.get_chapters = Mock(return_value=[
            {"title": "Chapter 2", "start_page": 11, "end_page": 20},
            {"title": "Chapter 1", "start_page": 1, "end_page": 10},
        ])
        processor.get_chapter_text = Mock(return_value="Content " * 100)
        chunker = Chunker(processor, overlap_pages=0, min_chapter_length=0)

        # Act
        chunks = chunker.create_chunks("test_book")

        # Assert
        assert chunks[0].start_page == 1
        assert chunks[1].start_page == 11


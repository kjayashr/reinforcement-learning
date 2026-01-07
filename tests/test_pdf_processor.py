"""Tests for PDFProcessor text handling helpers."""

from unittest.mock import Mock

from src.pdf_processor import PDFProcessor
from src.config import BookProcessingConfig


class _MockPage:
    def get_text(self, mode="text"):
        if mode == "dict":
            return {"blocks": []}
        return ""


def _make_processor(strict: bool = False) -> PDFProcessor:
    processor = PDFProcessor.__new__(PDFProcessor)
    processor.book_config = BookProcessingConfig(chapter_detection_strict=strict)
    processor.chapter_patterns = PDFProcessor.CHAPTER_PATTERNS.copy()
    return processor


def test_detect_chapter_start_returns_title_from_next_line():
    processor = _make_processor()
    text = "Chapter 1\nThe Art of Influence\nBody text..."

    is_chapter, title = processor._detect_chapter_start(text, _MockPage())

    assert is_chapter is True
    assert title == "The Art of Influence"


def test_detect_chapter_start_falls_back_to_heading_line():
    processor = _make_processor()
    text = "Chapter 1: Introduction\n\nBody text..."

    is_chapter, title = processor._detect_chapter_start(text, _MockPage())

    assert is_chapter is True
    assert title == "Chapter 1: Introduction"


def test_detect_chapter_start_respects_strict_top_line_window():
    processor = _make_processor(strict=True)
    text = "\n\n\n\n\nChapter 2\nLate Title\nBody text..."

    is_chapter, title = processor._detect_chapter_start(text, _MockPage())

    assert is_chapter is False
    assert title is None


def test_dehyphenate_joins_split_words():
    processor = _make_processor()
    text = "The influ-\nence principle."

    result = processor._dehyphenate(text)

    assert result == "The influence principle."

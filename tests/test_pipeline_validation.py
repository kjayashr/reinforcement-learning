import os
import json
from pathlib import Path

import pytest

from src.pdf_processor import PDFProcessor
from src.chunker import Chunker
from src.models.gemini import validate_gemini_response, validate_principle_item, GeminiExtractor
from src.schemas.principle import Principle
from src.extractor import PrincipleExtractor
from src.models.base import BaseModelWrapper


def _get_test_pdf_path() -> Path | None:
    env_path = os.getenv("TEST_PDF_PATH")
    if env_path:
        path = Path(env_path)
        return path if path.exists() else None

    default_path = Path("Persuasion Engine - v0 - KK.docx.pdf")
    return default_path if default_path.exists() else None


def _sample_principle() -> dict:
    return {
        "principle_id": "cialdini_reciprocity_01",
        "name": "Reciprocity",
        "source": {
            "book": "Influence",
            "author": "Robert Cialdini",
            "chapter": 1,
            "page": 10,
            "page_range": "10-11",
        },
        "definition": "People feel obligated to return favors, which increases compliance when a gift or concession is offered first.",
        "triggers": ["price_objection", "stalling"],
        "signals": ["That seems expensive", "We are not ready", "Can you do better on price?"],
        "intervention": "Offer a small concession or favor before making a request to activate reciprocity.",
        "example_response": "If you can share your timeline, I can include a tailored benchmark analysis for your team.",
        "mechanism": "Social norms of reciprocity create psychological pressure to return favors, increasing compliance.",
        "counter_indicators": [],
        "related_principles": [],
    }


def test_pdf_extraction():
    """Validate PDF text extraction quality."""
    pdf_path = _get_test_pdf_path()
    if not pdf_path:
        pytest.skip("No PDF available for extraction test (set TEST_PDF_PATH)")

    processor = PDFProcessor(pdf_path)
    pages = processor.extract_all_pages()
    diagnostics = processor.get_diagnostics()

    print(f"Extracted {len(pages)} pages (diagnostics total: {diagnostics.total_pages})")
    assert len(pages) == diagnostics.total_pages
    assert pages[0].page_num == 1

    if len(pages) >= 50:
        print(f"Page 50 preview: {pages[49].text[:200]}")

    artifacts = processor.diagnostics.encoding_artifacts
    if artifacts:
        print(f"Encoding artifacts found: {artifacts[:5]}")

    processor.close()


def test_chunking_coverage():
    """Validate chapter detection and coverage."""
    pdf_path = _get_test_pdf_path()
    if not pdf_path:
        pytest.skip("No PDF available for chunking test (set TEST_PDF_PATH)")

    processor = PDFProcessor(pdf_path)
    processor.extract_all_pages()
    chunker = Chunker(processor, include_front_matter=False, include_back_matter=False)
    chunks = chunker.create_chunks("test_book")

    for chunk in chunks:
        print(f"{chunk.chapter_title}: {chunk.start_page}-{chunk.end_page} (excluded={chunk.is_excluded})")

    total_pages = processor.diagnostics.total_pages
    covered = set()
    overlaps = set()
    for chunk in chunks:
        for page in range(chunk.start_page, chunk.end_page + 1):
            if page in covered:
                overlaps.add(page)
            covered.add(page)

    assert len(covered) == total_pages
    assert not overlaps

    # Flag suspiciously short/long chunks
    lengths = [len(chunk.text) for chunk in chunks]
    if lengths:
        avg = sum(lengths) / len(lengths)
        for chunk in chunks:
            if len(chunk.text) < avg * 0.3 or len(chunk.text) > avg * 3:
                print(f"Suspicious size: {chunk.chapter_title} ({len(chunk.text)} chars, avg {avg:.0f})")

    processor.close()


def test_gemini_response_parsing():
    """Validate JSON parsing and schema validation."""
    sample = _sample_principle()
    raw = f"Here are the principles:\n```json\n[{json.dumps(sample)}]\n```"
    parsed, errors = validate_gemini_response(raw)
    assert parsed is not None

    principle, validation_errors = validate_principle_item(parsed[0])
    assert principle is not None
    assert not validation_errors

    wrapped = json.dumps({"principles": [sample]})
    parsed2, errors2 = validate_gemini_response(wrapped)
    assert isinstance(parsed2, list)
    assert len(parsed2) == 1

    empty, errors3 = validate_gemini_response("[]")
    assert empty == []

    truncated, errors4 = validate_gemini_response('[{"bad": ')
    assert truncated is None
    assert errors4


def test_retry_logic():
    """Validate retry behavior for various failure modes."""
    extractor = GeminiExtractor.__new__(GeminiExtractor)

    assert extractor._should_retry(Exception("429 rate limit"))
    assert extractor._should_retry(Exception("500 server error"))
    assert extractor._should_retry(Exception("timeout while reading"))
    assert not extractor._should_retry(Exception("400 bad request"))
    assert not extractor._should_retry(Exception("401 unauthorized"))
    assert not extractor._should_retry(Exception("content filtered"))


class _DummyModel(BaseModelWrapper):
    def __init__(self):
        super().__init__("dummy")

    def extract_principles(self, system_prompt: str, chapter_text: str, chapter_metadata: dict) -> list[Principle]:
        return []

    def validate_principle(self, principle: Principle, source_text: str) -> dict:
        return {}


def test_end_to_end_single_chapter():
    """Full pipeline test on one chapter."""
    pdf_path = _get_test_pdf_path()
    if not pdf_path:
        pytest.skip("No PDF available for end-to-end test (set TEST_PDF_PATH)")

    extractor = PrincipleExtractor(model_wrapper=_DummyModel())
    results = extractor.extract_from_book(
        "test_book",
        pdf_path,
        min_chapter_length=0,
        dry_run=True,
        max_chapters=1
    )
    assert len(results) == 1

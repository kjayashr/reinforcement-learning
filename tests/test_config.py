"""Tests for configuration helpers and page filtering behavior."""

from src.config import BookProcessingConfig, get_processing_config


def test_should_skip_page_respects_exclude_ranges():
    config = BookProcessingConfig(exclude_pages=[(2, 4)])

    assert config.should_skip_page(2) is True
    assert config.should_skip_page(4) is True
    assert config.should_skip_page(5) is False


def test_should_skip_page_respects_include_only_ranges():
    config = BookProcessingConfig(include_only=[(3, 5)])

    assert config.should_skip_page(2) is True
    assert config.should_skip_page(3) is False
    assert config.should_skip_page(5) is False
    assert config.should_skip_page(6) is True


def test_exclude_pages_take_precedence_over_include_only():
    config = BookProcessingConfig(exclude_pages=[(4, 4)], include_only=[(3, 5)])

    assert config.should_skip_page(4) is True


def test_get_processing_config_converts_list_ranges(monkeypatch):
    from src import config as config_module

    monkeypatch.setattr(
        config_module,
        "BOOKS",
        {
            "test_book": {
                "processing": {
                    "exclude_pages": [[1, 2], [5, 6]],
                    "include_only": [[3, 4]],
                }
            }
        },
    )

    processing = get_processing_config("test_book")

    assert processing.exclude_pages == [(1, 2), (5, 6)]
    assert processing.include_only == [(3, 4)]

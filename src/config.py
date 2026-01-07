"""Configuration settings and API keys."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Model settings
EXTRACTION_MODEL = os.getenv("EXTRACTION_MODEL", "gemini-2.0-flash-exp")
VALIDATION_MODEL = os.getenv("VALIDATION_MODEL", "claude-3-5-sonnet-20241022")
MAX_PRINCIPLES_PER_CHAPTER = int(os.getenv("MAX_PRINCIPLES_PER_CHAPTER", "8"))
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.7"))

# Rate limiting settings (15 RPM = 4s delay)
GEMINI_RATE_LIMIT_DELAY = float(os.getenv("GEMINI_RATE_LIMIT_DELAY", "4.0"))
GEMINI_REQUEST_TIMEOUT = int(os.getenv("GEMINI_REQUEST_TIMEOUT", "90"))
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "3"))

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
BOOKS_DIR = DATA_DIR / "books"
EXTRACTED_TEXT_DIR = DATA_DIR / "extracted_text"
PRINCIPLES_DIR = DATA_DIR / "principles"
PROMPTS_DIR = PROJECT_ROOT / "prompts"


@dataclass
class BookProcessingConfig:
    """Per-book processing configuration and guardrails."""
    
    # Page exclusions
    exclude_pages: List[Tuple[int, int]] = field(default_factory=list)  # [(start, end), ...]
    include_only: Optional[List[Tuple[int, int]]] = None  # If set, only these ranges
    
    # Front/back matter
    front_matter_offset: int = 0
    front_matter_end_page: Optional[int] = None
    back_matter_start_page: Optional[int] = None
    
    # Content filters
    skip_blank_pages: bool = True
    skip_image_only_pages: bool = True
    min_text_length: int = 50  # Min chars per page
    
    # Chapter detection
    custom_chapter_patterns: List[str] = field(default_factory=list)
    chapter_detection_strict: bool = False
    
    # Text processing
    dehyphenate: bool = True
    aggressive_header_footer_removal: bool = True
    
    # Extraction filters
    min_chapter_length: int = 1000
    
    def should_skip_page(self, page_num: int) -> bool:
        """
        Check if a page should be skipped based on configuration.
        
        Args:
            page_num: PDF page number (1-indexed)
            
        Returns:
            True if page should be skipped
        """
        # Check exclude ranges
        for start, end in self.exclude_pages:
            if start <= page_num <= end:
                return True
        
        # Check include_only (if specified, page must be in a range)
        if self.include_only:
            in_range = any(start <= page_num <= end for start, end in self.include_only)
            if not in_range:
                return True
        
        return False
    
    def is_front_matter_page(self, page_num: int) -> bool:
        """Check if page is in front matter based on configuration."""
        if self.front_matter_end_page:
            return page_num <= self.front_matter_end_page
        return False
    
    def is_back_matter_page(self, page_num: int) -> bool:
        """Check if page is in back matter based on configuration."""
        if self.back_matter_start_page:
            return page_num >= self.back_matter_start_page
        return False


# Book configurations - updated to match actual filenames
BOOKS = {
    "cialdini": {
        "file": "Influence  The psychology of Persuasion - Robert B.Cialdini.pdf",
        "author": "Robert Cialdini",
        "title": "Influence: The Psychology of Persuasion",
        # Processing controls (can be overridden per book)
        "processing": {
            # Example: exclude cover pages and index
            # "exclude_pages": [(1, 3), (200, 205)],
            
            # Front matter settings
            # "front_matter_end_page": 5,
            
            # Back matter settings
            # "back_matter_start_page": 195,
            
            # Content filters (defaults work for most books)
            "skip_blank_pages": True,
            "skip_image_only_pages": True,
            "min_text_length": 50,
            
            # Chapter detection
            # "custom_chapter_patterns": [r'^WEAPON\s+\d+'],
            
            # Text processing
            "dehyphenate": True,
            "aggressive_header_footer_removal": True,
            
            # Extraction filters
            "min_chapter_length": 1000,
        }
    },
    "kahneman": {
        "file": "1 Kahneman-Thinking-Fast-Slow.pdf",
        "author": "Daniel Kahneman",
        "title": "Thinking, Fast and Slow",
        "processing": {
            # Example configuration - adjust based on actual PDF structure
            # "exclude_pages": [(1, 2), (398, 400)],
            # "front_matter_end_page": 8,
            # "back_matter_start_page": 380,
            "skip_blank_pages": True,
            "skip_image_only_pages": True,
            "min_text_length": 50,
            "dehyphenate": True,
            "aggressive_header_footer_removal": True,
            "min_chapter_length": 1000,
        }
    },
    "voss": {
        "file": "1 Never Split the Difference.pdf",
        "author": "Chris Voss",
        "title": "Never Split the Difference",
        "processing": {
            # Example configuration - adjust based on actual PDF structure
            # "exclude_pages": [(1, 2)],
            # "front_matter_end_page": 6,
            # "back_matter_start_page": 280,
            "skip_blank_pages": True,
            "skip_image_only_pages": True,
            "min_text_length": 50,
            "dehyphenate": True,
            "aggressive_header_footer_removal": True,
            "min_chapter_length": 1000,
        }
    }
}


def get_book_config(book_id: str) -> dict:
    """
    Get full book configuration.
    
    Args:
        book_id: Book identifier
        
    Returns:
        Dictionary with book configuration or empty dict if not found
    """
    return BOOKS.get(book_id, {})


def get_processing_config(book_id: str) -> BookProcessingConfig:
    """
    Get processing configuration for a book with defaults.
    
    Args:
        book_id: Book identifier
        
    Returns:
        BookProcessingConfig instance with book-specific or default settings
    """
    book_config = BOOKS.get(book_id, {})
    processing_config = book_config.get("processing", {})
    
    # Convert exclude_pages from list of lists to list of tuples if needed
    if "exclude_pages" in processing_config:
        exclude_pages = processing_config["exclude_pages"]
        if exclude_pages and isinstance(exclude_pages[0], list):
            processing_config["exclude_pages"] = [tuple(pr) for pr in exclude_pages]
    
    # Convert include_only similarly
    if "include_only" in processing_config and processing_config["include_only"]:
        include_only = processing_config["include_only"]
        if isinstance(include_only[0], list):
            processing_config["include_only"] = [tuple(pr) for pr in include_only]
    
    return BookProcessingConfig(**processing_config)

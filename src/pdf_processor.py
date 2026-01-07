"""PDF text extraction with multi-column awareness, page number tracking, and robust error handling."""

import fitz  # PyMuPDF
from pathlib import Path
from dataclasses import dataclass, field
from rich.progress import Progress
from rich.console import Console
import re
from typing import Optional, Dict, List, Tuple
from collections import Counter

from .config import BookProcessingConfig

console = Console()


@dataclass
class PageContent:
    """Content of a single PDF page."""
    page_num: int  # PDF index (0-based internally, 1-based in API)
    printed_page_num: Optional[int] = None  # Printed page number (accounts for front-matter)
    text: str = ""
    is_blank: bool = False
    is_image_only: bool = False
    is_excluded: bool = False  # Excluded by configuration (e.g., exclude_pages)
    is_chapter_start: bool = False
    chapter_title: str | None = None
    encoding_artifacts: List[str] = field(default_factory=list)
    

@dataclass
class ExtractionDiagnostics:
    """Diagnostics from PDF extraction."""
    total_pages: int = 0
    blank_pages: int = 0
    image_only_pages: int = 0
    encoding_artifacts: List[str] = field(default_factory=list)
    password_protected: bool = False
    front_matter_offset: int = 0
    detected_headers: List[str] = field(default_factory=list)
    detected_footers: List[str] = field(default_factory=list)


class PDFProcessor:
    """Extract and structure text from PDF books with multi-column awareness."""
    
    # Common chapter heading patterns (expanded)
    CHAPTER_PATTERNS = [
        r'^Chapter\s+(\d+)',
        r'^CHAPTER\s+(\d+)',
        r'^Chapter\s+(One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|\d+)',
        r'^CHAPTER\s+(ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|\d+)',
        r'^PART\s+([IVXLC]+)',
        r'^Part\s+([IVXLC]+)',
        r'^PART\s+(ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|\d+)',
        r'^Part\s+(One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|\d+)',
        r'^\d+\.\s+[A-Z]',  # "1. Introduction"
        r'^\d+\s+[A-Z]',  # "1 Weapons of Influence"
    ]
    
    # Encoding artifacts to detect
    ENCODING_ARTIFACTS = {
        "â€™": "'",
        "â€œ": "“",
        "â€\u009d": "”",
        "â€”": "—",
        "â€“": "–",
        "â€¦": "...",
        "Â": " ",  # Non-breaking space artifact
    }
    
    def __init__(
        self,
        pdf_path: str | Path,
        front_matter_offset: int = 0,
        dehyphenate: bool = True,
        book_config: Optional[BookProcessingConfig] = None
    ):
        """
        Initialize PDF processor.
        
        Args:
            pdf_path: Path to PDF file
            front_matter_offset: Offset for front-matter (e.g., if printed page 1 starts at PDF page 10, offset is 9)
            dehyphenate: Whether to attempt de-hyphenation of words split across lines (overridden by book_config)
            book_config: Optional book-specific processing configuration
        """
        self.pdf_path = Path(pdf_path)
        self.book_config = book_config or BookProcessingConfig()
        
        # Use config values if provided, otherwise use parameters (for backward compatibility)
        self.front_matter_offset = self.book_config.front_matter_offset if book_config else front_matter_offset
        self.dehyphenate = self.book_config.dehyphenate if book_config else dehyphenate
        
        self.diagnostics = ExtractionDiagnostics()
        self.diagnostics.front_matter_offset = self.front_matter_offset
        self.header_footer_lines: Dict[str, int] = Counter()  # Track repeated lines across pages
        self.processed_pages: int = 0
        
        # Combine default and custom chapter patterns
        self.chapter_patterns = self.CHAPTER_PATTERNS.copy()
        if book_config and book_config.custom_chapter_patterns:
            self.chapter_patterns.extend(book_config.custom_chapter_patterns)
        
        # Check if PDF exists
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {self.pdf_path}")
        
        # Open PDF with error handling
        try:
            self.doc = fitz.open(self.pdf_path)
            self.diagnostics.total_pages = len(self.doc)
        except Exception as e:
            if "encrypted" in str(e).lower() or "password" in str(e).lower():
                self.diagnostics.password_protected = True
                raise ValueError(f"PDF is password-protected: {self.pdf_path}") from e
            raise RuntimeError(f"Failed to open PDF {self.pdf_path}: {e}") from e
        
        # Check if PDF is encrypted
        if self.doc.is_encrypted:
            if not self.doc.authenticate(""):  # Try empty password
                self.diagnostics.password_protected = True
                self.doc.close()
                raise ValueError(f"PDF is password-protected: {self.pdf_path}")
        
        self.pages: list[PageContent] = []
    
    def extract_all_pages(self, progress: Progress | None = None) -> list[PageContent]:
        """Extract text from all pages with multi-column awareness and metadata."""
        
        task_id = None
        if progress:
            task_id = progress.add_task(
                f"Extracting {self.pdf_path.name}",
                total=len(self.doc)
            )
        
        # First pass: collect header/footer candidates from all pages
        self._collect_header_footer_candidates()
        
        # Second pass: extract text from each page
        for page_num in range(len(self.doc)):
            pdf_page_num = page_num + 1  # 1-indexed
            page = self.doc[page_num]
            
            # Check if page should be excluded based on configuration
            is_excluded = self.book_config.should_skip_page(pdf_page_num)
            
            # Check if page is blank or image-only
            is_blank, is_image_only = self._check_page_content(page)
            
            # Skip blank/image-only pages if configured to do so
            if is_blank and self.book_config.skip_blank_pages:
                self.diagnostics.blank_pages += 1
                self.pages.append(PageContent(
                    page_num=pdf_page_num,
                    printed_page_num=self._get_printed_page_num(pdf_page_num),
                    text="",
                    is_blank=True,
                    is_excluded=is_excluded or self.book_config.skip_blank_pages
                ))
                if progress and task_id:
                    progress.update(task_id, advance=1)
                continue
            
            if is_image_only and self.book_config.skip_image_only_pages:
                self.diagnostics.image_only_pages += 1
                # Try OCR or mark as image-only
                try:
                    text = page.get_text("text")
                except:
                    text = ""
                
                self.pages.append(PageContent(
                    page_num=pdf_page_num,
                    printed_page_num=self._get_printed_page_num(pdf_page_num),
                    text=text,
                    is_image_only=True,
                    is_excluded=is_excluded or self.book_config.skip_image_only_pages
                ))
                if progress and task_id:
                    progress.update(task_id, advance=1)
                continue
            
            # Skip excluded pages
            if is_excluded:
                self.pages.append(PageContent(
                    page_num=pdf_page_num,
                    printed_page_num=self._get_printed_page_num(pdf_page_num),
                    text="",
                    is_excluded=True
                ))
                if progress and task_id:
                    progress.update(task_id, advance=1)
                continue
            
            # Extract text with multi-column awareness
            text = self._extract_text_multi_column(page)
            
            # Skip pages with text below minimum length
            if len(text.strip()) < self.book_config.min_text_length:
                self.pages.append(PageContent(
                    page_num=pdf_page_num,
                    printed_page_num=self._get_printed_page_num(pdf_page_num),
                    text=text,
                    is_excluded=True
                ))
                if progress and task_id:
                    progress.update(task_id, advance=1)
                continue
            
            # Clean and process text
            text, encoding_artifacts = self._clean_text(text, pdf_page_num)
            
            if encoding_artifacts:
                self.diagnostics.encoding_artifacts.extend(encoding_artifacts)
            
            # Detect chapter boundaries (use strict mode if configured)
            is_chapter, chapter_title = self._detect_chapter_start(text, page)
            
            self.pages.append(PageContent(
                page_num=pdf_page_num,
                printed_page_num=self._get_printed_page_num(pdf_page_num),
                text=text,
                is_chapter_start=is_chapter,
                chapter_title=chapter_title,
                encoding_artifacts=encoding_artifacts,
                is_excluded=is_excluded
            ))
            
            if progress and task_id:
                progress.update(task_id, advance=1)
        
        self.processed_pages = len(self.pages)
        return self.pages
    
    def _get_printed_page_num(self, pdf_page_num: int) -> int:
        """Convert PDF page number to printed page number."""
        return pdf_page_num + self.front_matter_offset
    
    def _check_page_content(self, page) -> Tuple[bool, bool]:
        """Check if page is blank or image-only."""
        # Get text to check if blank
        try:
            text = page.get_text("text").strip()
            if not text:
                # Check if page has images
                image_list = page.get_images()
                if image_list:
                    return False, True  # Image-only
                return True, False  # Blank
        except:
            return True, False
        
        return False, False
    
    def _extract_text_multi_column(self, page) -> str:
        """
        Extract text with multi-column awareness.
        Uses dict/blocks mode to get positioned text, then sorts by y/x coordinates.
        Falls back to text mode if dict/blocks fails.
        """
        try:
            # Try dict mode first (gives us structured blocks with positions)
            try:
                blocks = page.get_text("dict")
                text = self._reconstruct_text_from_dict(blocks)
                if text.strip():
                    return text
            except:
                pass
            
            # Try blocks mode (alternative structured format)
            try:
                blocks = page.get_text("blocks")
                text = self._reconstruct_text_from_blocks(blocks)
                if text.strip():
                    return text
            except:
                pass
            
            # Fallback to simple text mode
            return page.get_text("text")
            
        except Exception as e:
            console.print(f"[yellow]Warning: Multi-column extraction failed, using text mode: {e}[/yellow]")
            return page.get_text("text")
    
    def _reconstruct_text_from_dict(self, blocks_dict: dict) -> str:
        """Reconstruct text from dict format, sorting blocks by y then x coordinates."""
        if "blocks" not in blocks_dict:
            return ""
        
        all_blocks = []
        for block in blocks_dict["blocks"]:
            if "lines" in block:  # Text block
                for line in block["lines"]:
                    spans = []
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        if text:
                            bbox = span.get("bbox", [0, 0, 0, 0])
                            spans.append({
                                "text": text,
                                "y": bbox[1],  # Top y-coordinate
                                "x": bbox[0],  # Left x-coordinate
                                "bbox": bbox
                            })
                    
                    if spans:
                        # Sort spans by y (top to bottom), then x (left to right)
                        spans.sort(key=lambda s: (s["y"], s["x"]))
                        line_text = " ".join(s["text"] for s in spans)
                        all_blocks.append({
                            "text": line_text,
                            "y": spans[0]["y"],
                            "x": spans[0]["x"]
                        })
        
        # Sort all lines by y then x
        all_blocks.sort(key=lambda b: (b["y"], b["x"]))
        
        # Join lines, preserving intentional line breaks
        lines = [b["text"] for b in all_blocks]
        return "\n".join(lines)
    
    def _reconstruct_text_from_blocks(self, blocks: list) -> str:
        """Reconstruct text from blocks format, sorting by y then x coordinates."""
        text_blocks = []
        
        for block in blocks:
            if len(block) >= 5:  # (x0, y0, x1, y1, text, ...)
                text = block[4].strip() if isinstance(block[4], str) else ""
                if text:
                    text_blocks.append({
                        "text": text,
                        "y": block[1],  # Top y-coordinate
                        "x": block[0],  # Left x-coordinate
                        "bbox": block[:4]
                    })
        
        # Sort by y then x
        text_blocks.sort(key=lambda b: (b["y"], b["x"]))
        
        # Join with line breaks
        lines = [b["text"] for b in text_blocks]
        return "\n".join(lines)
    
    def _collect_header_footer_candidates(self):
        """First pass: collect potential header/footer lines from all pages."""
        for page_num in range(len(self.doc)):
            page = self.doc[page_num]
            try:
                text = page.get_text("text")
                lines = text.split('\n')
                
                # Check first and last few lines of each page
                for i, line in enumerate(lines[:3]):  # First 3 lines
                    line_clean = line.strip()
                    if line_clean and len(line_clean) < 100:
                        self.header_footer_lines[line_clean] += 1
                
                for i, line in enumerate(lines[-3:]):  # Last 3 lines
                    line_clean = line.strip()
                    if line_clean and len(line_clean) < 100:
                        self.header_footer_lines[line_clean] += 1
            except:
                continue
        
        # Identify headers/footers that appear on many pages
        total_pages = len(self.doc)
        threshold = max(2, int(total_pages * 0.3))  # Appear on at least 30% of pages
        
        self.diagnostics.detected_headers = []
        self.diagnostics.detected_footers = []
        
        for line, count in self.header_footer_lines.items():
            if count >= threshold:
                # Simple heuristic: lines at top are headers, at bottom are footers
                # We'll filter these during extraction
                if line not in self.diagnostics.detected_headers:
                    self.diagnostics.detected_headers.append(line)
                if line not in self.diagnostics.detected_footers:
                    self.diagnostics.detected_footers.append(line)
    
    def _clean_text(self, text: str, page_num: int) -> Tuple[str, List[str]]:
        """Clean text with encoding artifact detection and header/footer removal."""
        encoding_artifacts = []
        
        # Detect and fix encoding artifacts
        for artifact, replacement in self.ENCODING_ARTIFACTS.items():
            if artifact in text:
                encoding_artifacts.append(f"{artifact} -> {replacement} (page {page_num})")
                text = text.replace(artifact, replacement)
        
        # Remove repeated header/footer lines
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line_stripped = line.strip()
            # Skip if this line is a detected header/footer (appears on many pages)
            if line_stripped in self.diagnostics.detected_headers:
                continue
            if line_stripped in self.diagnostics.detected_footers:
                continue
            # Skip standalone page numbers
            if re.match(r'^\d+\s*$', line_stripped):
                continue
            
            cleaned_lines.append(line)
        
        text = '\n'.join(cleaned_lines)
        
        # Remove excessive whitespace (but preserve paragraph structure)
        text = re.sub(r'\n{4,}', '\n\n\n', text)  # Max 3 consecutive newlines
        text = re.sub(r'[ \t]+', ' ', text)  # Collapse spaces/tabs
        text = re.sub(r' \n', '\n', text)  # Remove trailing spaces
        
        # Optional de-hyphenation
        if self.dehyphenate:
            text = self._dehyphenate(text)
        
        return text.strip(), encoding_artifacts
    
    def _dehyphenate(self, text: str) -> str:
        """
        Attempt to de-hyphenate words split across lines.
        Looks for words ending with '-' followed by newline and lowercase continuation.
        """
        # Pattern: word ending with hyphen, newline, lowercase word continuation
        pattern = r'([a-zA-Z]+)-\s*\n\s*([a-z][a-zA-Z]*)'
        
        def replace_hyphen(match):
            return match.group(1) + match.group(2)
        
        return re.sub(pattern, replace_hyphen, text)
    
    def _detect_chapter_start(self, text: str, page) -> Tuple[bool, Optional[str]]:
        """
        Detect if page starts a new chapter.
        Restricts detection to top-of-page text and (if available) heading-sized blocks.
        """
        if not text.strip():
            return False, None
        
        # Get first 10 lines for chapter detection
        first_lines = '\n'.join(text.split('\n')[:10])
        
        # Also check if there are heading-sized blocks at the top
        is_heading = False
        try:
            blocks = page.get_text("dict")
            if "blocks" in blocks and blocks["blocks"]:
                # Check first text block for large font size (likely heading)
                for block in blocks["blocks"][:3]:  # Check first 3 blocks
                    if "lines" in block:
                        for line in block["lines"]:
                            for span in line.get("spans", []):
                                font_size = span.get("size", 0)
                                # Heading fonts are typically larger than body text (12pt+)
                                if font_size >= 14:
                                    is_heading = True
                                    break
                            if is_heading:
                                break
                    if is_heading:
                        break
        except:
            pass
        
        # Only check first few lines (top-of-page restriction) if strict mode is enabled
        lines_to_check = 5 if self.book_config.chapter_detection_strict else 10
        first_lines = '\n'.join(text.split('\n')[:lines_to_check])
        
        for pattern in self.chapter_patterns:
            match = re.search(pattern, first_lines, re.MULTILINE)
            if match:
                # Extract chapter title (next non-empty line after pattern match)
                lines = first_lines.split('\n')
                for i, line in enumerate(lines):
                    if re.search(pattern, line):
                        # Look for title in next few lines
                        for j in range(i + 1, min(i + 3, len(lines))):
                            if lines[j].strip() and len(lines[j].strip()) > 3:
                                title = lines[j].strip()
                                return True, title
                        # Fallback to matched line
                        return True, line.strip()
        
        return False, None
    
    def get_chapters(self) -> list[dict]:
        """Get chapter boundaries from extracted pages."""
        if not self.pages:
            self.extract_all_pages()
        
        chapters = []
        current_chapter = None
        
        for page in self.pages:
            # Skip blank pages for chapter detection
            if page.is_blank:
                continue
            
            if page.is_chapter_start:
                if current_chapter:
                    current_chapter['end_page'] = page.page_num - 1
                    current_chapter['end_printed_page'] = self._get_printed_page_num(page.page_num - 1)
                    chapters.append(current_chapter)
                
                current_chapter = {
                    'title': page.chapter_title,
                    'start_page': page.page_num,
                    'start_printed_page': page.printed_page_num,
                    'end_page': None,
                    'end_printed_page': None
                }
        
        # Close last chapter
        if current_chapter:
            current_chapter['end_page'] = self.pages[-1].page_num
            current_chapter['end_printed_page'] = self.pages[-1].printed_page_num
            chapters.append(current_chapter)
        
        # Sort chapters by start_page to ensure correct order
        chapters.sort(key=lambda ch: ch['start_page'])
        
        return chapters
    
    def get_chapter_text(self, start_page: int, end_page: int, exclude_pages: bool = True) -> str:
        """
        Get combined text for a page range with printed page numbers.
        
        Args:
            start_page: Start page number (1-indexed)
            end_page: End page number (1-indexed)
            exclude_pages: If True, skip pages marked as excluded
        
        Returns:
            Combined text from pages in range
        """
        if not self.pages:
            self.extract_all_pages()
        
        texts = []
        for page in self.pages:
            if start_page <= page.page_num <= end_page:
                # Skip excluded pages if requested
                if exclude_pages and page.is_excluded:
                    continue
                
                page_label = f"Page {page.printed_page_num or page.page_num}"
                texts.append(f"[{page_label}]\n{page.text}")
        
        return '\n\n'.join(texts)
    
    def get_diagnostics(self) -> ExtractionDiagnostics:
        """Get extraction diagnostics."""
        return self.diagnostics
    
    def close(self):
        """Close the PDF document."""
        if hasattr(self, 'doc'):
            self.doc.close()

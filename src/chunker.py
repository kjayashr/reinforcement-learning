"""Smart chapter/section chunking with overlap handling, front/back-matter support, and validation."""

from typing import List, Dict, Optional, Tuple
from .pdf_processor import PDFProcessor, PageContent
from .schemas.principle import ChapterChunk
from .config import BookProcessingConfig
from rich.console import Console
import re

console = Console()


class Chunker:
    """Handles intelligent chunking of book chapters with overlap and validation."""
    
    # Front matter patterns
    FRONT_MATTER_PATTERNS = [
        r'^preface',
        r'^introduction',
        r'^foreword',
        r'^acknowledg',
        r'^table of contents',
        r'^contents',
        r'^dedication',
    ]
    
    # Back matter patterns
    BACK_MATTER_PATTERNS = [
        r'^notes',
        r'^references',
        r'^bibliography',
        r'^index',
        r'^appendix',
        r'^glossary',
        r'^acknowledgment',
    ]
    
    def __init__(
        self,
        processor: PDFProcessor,
        overlap_pages: int = 2,
        include_front_matter: bool = False,
        include_back_matter: bool = False,
        min_chapter_length: int = 500,
        max_chunk_size: int = 10000,  # Fallback chunk size if no chapters found
        chunk_overlap: int = 200,  # Character overlap for fixed-size chunks
        book_config: Optional[BookProcessingConfig] = None
    ):
        """
        Initialize chunker.
        
        Args:
            processor: PDFProcessor instance with extracted pages
            overlap_pages: Number of pages to overlap at chapter boundaries
            include_front_matter: Whether to include front matter (Preface, Introduction, etc.)
            include_back_matter: Whether to include back matter (Notes, Index, Bibliography, etc.)
            min_chapter_length: Minimum chapter text length to include (overridden by book_config)
            max_chunk_size: Maximum chunk size for fixed-size fallback chunking
            chunk_overlap: Character overlap for fixed-size chunks
            book_config: Optional book-specific processing configuration
        """
        self.processor = processor
        self.book_config = book_config or BookProcessingConfig()
        
        # Use config values if provided, otherwise use parameters (for backward compatibility)
        self.overlap_pages = overlap_pages
        self.include_front_matter = include_front_matter
        self.include_back_matter = include_back_matter
        self.min_chapter_length = self.book_config.min_chapter_length if book_config else min_chapter_length
        self.max_chunk_size = max_chunk_size
        self.chunk_overlap = chunk_overlap
    
    def create_chunks(self, book_id: str) -> List[ChapterChunk]:
        """
        Create chapter chunks from processed PDF.
        
        Args:
            book_id: Identifier for the book (e.g., "cialdini")
            
        Returns:
            List of ChapterChunk objects with overlap metadata
        """
        if not self.processor.pages:
            self.processor.extract_all_pages()
        
        chapters = self.processor.get_chapters()
        
        # Mark front/back matter based on settings
        chapters = self._mark_matter(chapters)
        
        # If no chapters found, fall back to fixed-size chunking
        if not chapters:
            console.print("[yellow]No chapters detected, using fixed-size chunking fallback[/yellow]")
            return self._create_fixed_size_chunks(book_id)
        
        # Ensure chapters are sorted by start_page
        chapters = sorted(chapters, key=lambda ch: ch['start_page'])

        chunks = []

        # Add front matter chunk if there is a gap before the first chapter
        total_pages = self.processor.diagnostics.total_pages or len(self.processor.pages)
        front_matter_end = self.book_config.front_matter_end_page or (chapters[0]["start_page"] - 1 if chapters else 0)
        
        if chapters and chapters[0]["start_page"] > 1:
            # Determine actual front matter end (use config or gap before first chapter)
            front_end = min(front_matter_end, chapters[0]["start_page"] - 1) if front_matter_end else chapters[0]["start_page"] - 1
            
            if front_end >= 1:
                front_chunk = ChapterChunk(
                    book_id=book_id,
                    chapter_number="front_matter",
                    chapter_title="Front Matter",
                    start_page=1,
                    end_page=front_end,
                    text=self.processor.get_chapter_text(1, front_end),
                    is_excluded=not self.include_front_matter
                )
                if front_chunk.is_excluded:
                    console.print("[dim]Excluding front matter pages from extraction[/dim]")
                chunks.append(front_chunk)

        for idx, chapter in enumerate(chapters):
            # Calculate page range with overlap
            start_page = chapter['start_page']
            end_page = chapter['end_page']
            text_start_page = max(1, start_page - self.overlap_pages)
            text_end_page = min(total_pages, end_page + self.overlap_pages)
            
            # Get text for this chunk
            text = self.processor.get_chapter_text(text_start_page, text_end_page)
            
            # Skip very short chapters
            if len(text) < self.min_chapter_length:
                console.print(
                    f"[dim]Skipping short chapter: {chapter.get('title', 'Unknown')} "
                    f"({len(text)} chars < {self.min_chapter_length})[/dim]"
                )
                continue
            
            # Calculate overlap info
            overlap_start = start_page - text_start_page
            overlap_end = text_end_page - end_page
            
            chunk = ChapterChunk(
                book_id=book_id,
                chapter_number=idx + 1,
                chapter_title=chapter.get('title', f"Chapter {idx + 1}"),
                start_page=chapter['start_page'],  # Actual start, not overlap
                end_page=end_page,
                text=text,
                # Store overlap metadata in text or use metadata field if available
                overlap_pages_start=overlap_start,
                overlap_pages_end=overlap_end,
                is_excluded=chapter.get("is_excluded", False)
            )
            
            chunks.append(chunk)

        # Add back matter chunk if there is a gap after the last chapter
        if chapters:
            back_matter_start = self.book_config.back_matter_start_page or (chapters[-1]["end_page"] + 1)
            
            # Determine actual back matter start (use config or gap after last chapter)
            if back_matter_start and back_matter_start <= total_pages:
                back_start = max(back_matter_start, chapters[-1]["end_page"] + 1)
                
                if back_start <= total_pages:
                    back_chunk = ChapterChunk(
                        book_id=book_id,
                        chapter_number="back_matter",
                        chapter_title="Back Matter",
                        start_page=back_start,
                        end_page=total_pages,
                        text=self.processor.get_chapter_text(back_start, total_pages),
                        is_excluded=not self.include_back_matter
                    )
                    if back_chunk.is_excluded:
                        console.print("[dim]Excluding back matter pages from extraction[/dim]")
                    chunks.append(back_chunk)
            elif chapters[-1]["end_page"] < total_pages:
                # No config, but there's a gap
                back_chunk = ChapterChunk(
                    book_id=book_id,
                    chapter_number="back_matter",
                    chapter_title="Back Matter",
                    start_page=chapters[-1]["end_page"] + 1,
                    end_page=total_pages,
                    text=self.processor.get_chapter_text(
                        chapters[-1]["end_page"] + 1,
                        total_pages
                    ),
                    is_excluded=not self.include_back_matter
                )
                if back_chunk.is_excluded:
                    console.print("[dim]Excluding back matter pages from extraction[/dim]")
                chunks.append(back_chunk)
        
        # Validate chunk coverage
        self._validate_coverage(chunks)
        
        # Final sort by start_page to ensure chunks are in correct order
        chunks.sort(key=lambda ch: ch.start_page)
        
        return chunks
    
    def _mark_matter(self, chapters: List[Dict]) -> List[Dict]:
        """Mark front/back matter based on settings without dropping coverage."""
        marked = []
        
        for chapter in chapters:
            title = chapter.get('title', '').lower()
            
            # Check if it's front matter
            is_front_matter = any(re.search(pattern, title, re.IGNORECASE) for pattern in self.FRONT_MATTER_PATTERNS)
            if is_front_matter:
                chapter["is_excluded"] = not self.include_front_matter
                if chapter["is_excluded"]:
                    console.print(f"[dim]Excluding front matter: {chapter.get('title')}[/dim]")
            
            # Check if it's back matter
            is_back_matter = any(re.search(pattern, title, re.IGNORECASE) for pattern in self.BACK_MATTER_PATTERNS)
            if is_back_matter:
                chapter["is_excluded"] = not self.include_back_matter
                if chapter["is_excluded"]:
                    console.print(f"[dim]Excluding back matter: {chapter.get('title')}[/dim]")
            
            marked.append(chapter)
        
        return marked
    
    def _create_fixed_size_chunks(self, book_id: str) -> List[ChapterChunk]:
        """
        Create fixed-size chunks with overlap when no chapters are detected.
        Useful for PDFs without clear chapter structure.
        """
        if not self.processor.pages:
            self.processor.extract_all_pages()
        
        # Combine all text
        all_text = []
        current_page = None
        page_start = 0
        
        for page in self.processor.pages:
            if page.is_blank:
                continue
            
            page_text = page.text.strip()
            if not page_text:
                continue
            
            if current_page is None:
                current_page = page.page_num
                page_start = len('\n\n'.join(all_text)) if all_text else 0
            
            all_text.append(f"[Page {page.printed_page_num or page.page_num}]\n{page_text}")
        
        full_text = '\n\n'.join(all_text)
        
        # Split into chunks with overlap
        chunks = []
        chunk_idx = 1
        start = 0
        
        while start < len(full_text):
            end = start + self.max_chunk_size
            
            # Try to break at sentence/paragraph boundary
            if end < len(full_text):
                # Look for paragraph break within last 500 chars
                break_point = end
                for i in range(end, max(start + self.max_chunk_size - 500, start), -1):
                    if full_text[i:i+2] == '\n\n':
                        break_point = i + 2
                        break
                    elif full_text[i] == '.' and i + 1 < len(full_text) and full_text[i+1] == ' ':
                        break_point = i + 2
                        break
                end = break_point
            
            chunk_text = full_text[start:end]
            
            # Extract page range from chunk text
            page_matches = re.findall(r'\[Page (\d+)\]', chunk_text)
            start_page = int(page_matches[0]) if page_matches else chunk_idx
            end_page = int(page_matches[-1]) if page_matches else chunk_idx
            
            if len(chunk_text.strip()) >= self.min_chapter_length:
                chunk = ChapterChunk(
                    book_id=book_id,
                    chapter_number=f"chunk_{chunk_idx}",
                    chapter_title=f"Section {chunk_idx} (pages {start_page}-{end_page})",
                    start_page=start_page,
                    end_page=end_page,
                    text=chunk_text,
                    overlap_pages_start=0,
                    overlap_pages_end=0
                )
                chunks.append(chunk)
                chunk_idx += 1
            
            # Move start position with overlap
            start = end - self.chunk_overlap
            if start >= len(full_text):
                break
        
        return chunks
    
    def _validate_coverage(self, chunks: List[ChapterChunk]):
        """
        Validate chunk coverage:
        - Check for gaps between chunks
        - Check for unintended overlaps
        - Flag suspiciously short/long chunks
        - Validate page ranges are logical
        - Check for duplicate chapter numbers
        """
        if not chunks:
            console.print("[yellow]Warning: No chunks created for validation[/yellow]")
            return
        
        chunks_sorted = sorted(chunks, key=lambda ch: ch.start_page)
        issues = []
        warnings = []
        
        # Check for duplicate chapter numbers
        chapter_numbers = {}
        for chunk in chunks_sorted:
            ch_num = str(chunk.chapter_number)
            if ch_num in chapter_numbers:
                warnings.append(
                    f"Duplicate chapter number '{ch_num}': "
                    f"'{chapter_numbers[ch_num]}' and '{chunk.chapter_title}'"
                )
            else:
                chapter_numbers[ch_num] = chunk.chapter_title
        
        # Validate page ranges are logical
        for chunk in chunks_sorted:
            if chunk.start_page > chunk.end_page:
                issues.append(
                    f"Invalid page range in '{chunk.chapter_title}': "
                    f"start_page ({chunk.start_page}) > end_page ({chunk.end_page})"
                )
            if chunk.start_page < 1:
                issues.append(
                    f"Invalid start_page in '{chunk.chapter_title}': {chunk.start_page} (must be >= 1)"
                )
            if not chunk.text or len(chunk.text.strip()) == 0:
                warnings.append(
                    f"Empty text in '{chunk.chapter_title}' (pages {chunk.start_page}-{chunk.end_page})"
                )
        
        # Check for gaps (only for non-excluded chunks)
        non_excluded = [ch for ch in chunks_sorted if not ch.is_excluded]
        for i in range(len(non_excluded) - 1):
            current_end = non_excluded[i].end_page
            next_start = non_excluded[i + 1].start_page
            
            gap = next_start - current_end - 1
            if gap > 0:
                warnings.append(
                    f"Gap detected: {gap} pages between "
                    f"'{non_excluded[i].chapter_title}' and '{non_excluded[i + 1].chapter_title}'"
                )
        
        # Check for overlaps (only for non-excluded chunks)
        for i in range(len(non_excluded) - 1):
            current_end = non_excluded[i].end_page
            next_start = non_excluded[i + 1].start_page
            
            if current_end >= next_start:
                overlap = current_end - next_start + 1
                # Allow intentional overlap, but warn if excessive
                if overlap > self.overlap_pages * 2:
                    warnings.append(
                        f"Large overlap: {overlap} pages between "
                        f"'{non_excluded[i].chapter_title}' and '{non_excluded[i + 1].chapter_title}' "
                        f"(expected ~{self.overlap_pages})"
                    )
        
        # Check for suspiciously short/long chunks (only non-excluded)
        if len(non_excluded) > 1:
            avg_length = sum(len(ch.text) for ch in non_excluded) / len(non_excluded)
            for chunk in non_excluded:
                length = len(chunk.text)
                if length < avg_length * 0.2 and length < self.min_chapter_length:
                    warnings.append(
                        f"Very short chunk: '{chunk.chapter_title}' "
                        f"({length} chars, avg: {avg_length:.0f})"
                    )
                elif length > avg_length * 5:
                    warnings.append(
                        f"Very long chunk: '{chunk.chapter_title}' "
                        f"({length} chars, avg: {avg_length:.0f})"
                    )
        
        # Report issues and warnings
        if issues:
            console.print("[red]Chunking validation errors:[/red]")
            for issue in issues:
                console.print(f"  [red]✗ {issue}[/red]")
        
        if warnings:
            console.print("[yellow]Chunking validation warnings:[/yellow]")
            for warning in warnings:
                console.print(f"  [yellow]⚠ {warning}[/yellow]")
        
        if not issues and not warnings:
            console.print("[green]✓ Chunk coverage validated: no issues[/green]")
        elif not issues:
            console.print("[green]✓ Chunk coverage validated: minor warnings only[/green]")
    
    def get_chunk_text(self, chunk: ChapterChunk) -> str:
        """Get the text content for a chunk."""
        return self.processor.get_chapter_text(chunk.start_page, chunk.end_page)

"""Core extraction logic coordinating PDF processing and LLM extraction."""

from pathlib import Path
from typing import List, Optional
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .pdf_processor import PDFProcessor
from .chunker import Chunker
from .models.gemini import GeminiExtractor
from .models.base import BaseModelWrapper
from .schemas.principle import Principle, ChapterChunk, ExtractionResult
from .config import (
    PROMPTS_DIR, EXTRACTION_MODEL, BOOKS,
    GEMINI_RATE_LIMIT_DELAY, GEMINI_REQUEST_TIMEOUT, GEMINI_MAX_RETRIES,
    get_processing_config
)
from .logger import get_logger
from datetime import datetime

console = Console()


class PrincipleExtractor:
    """Main extraction coordinator."""
    
    def __init__(self, model_wrapper: Optional[BaseModelWrapper] = None):
        """
        Initialize extractor.
        
        Args:
            model_wrapper: Optional custom model wrapper (defaults to Gemini)
        """
        if model_wrapper is None:
            self.model = GeminiExtractor(
                EXTRACTION_MODEL,
                rate_limit_delay=GEMINI_RATE_LIMIT_DELAY,
                request_timeout=GEMINI_REQUEST_TIMEOUT,
                max_retries=GEMINI_MAX_RETRIES
            )
        else:
            self.model = model_wrapper
        self.system_prompt = (PROMPTS_DIR / "extraction_system.txt").read_text()
        
        # Try to load user prompt if it exists
        user_prompt_path = PROMPTS_DIR / "extraction_user.txt"
        if user_prompt_path.exists():
            self.user_prompt_template = user_prompt_path.read_text()
        else:
            self.user_prompt_template = None
    
    def extract_from_book(
        self,
        book_id: str,
        pdf_path: Path,
        min_chapter_length: int = 1000,
        dry_run: bool = False,
        max_chapters: int = None
    ) -> List[ExtractionResult]:
        """
        Extract principles from an entire book.
        
        Args:
            book_id: Book identifier
            pdf_path: Path to PDF file
            min_chapter_length: Minimum chapter text length to process
            
        Returns:
            List of ExtractionResult objects
        """
        console.print(f"\n[bold blue]Processing: {pdf_path.name}[/bold blue]")
        
        # Load book-specific processing configuration
        book_config = get_processing_config(book_id)
        
        # Process PDF with book configuration
        processor = PDFProcessor(pdf_path, book_config=book_config)
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Extracting PDF text...", total=None)
            processor.extract_all_pages()
            progress.update(task, completed=True)
        
        # Create chunks with book configuration
        chunker = Chunker(processor, book_config=book_config)
        chunks = chunker.create_chunks(book_id)
        console.print(f"Created {len(chunks)} chapter chunks")
        
        # Limit chunks if specified
        if max_chapters:
            chunks = chunks[:max_chapters]
            console.print(f"[yellow]Limited to first {max_chapters} chapters[/yellow]")
        
        results = []
        
        with Progress(console=console) as progress:
            task = progress.add_task(
                "Extracting principles..." if not dry_run else "Dry run (no API calls)...",
                total=len(chunks)
            )
            
            for chunk in chunks:
                if chunk.is_excluded:
                    console.print(
                        f"  [dim]Skipping excluded section: {chunk.chapter_title} "
                        f"(pages {chunk.start_page}-{chunk.end_page})[/dim]"
                    )
                    result = ExtractionResult(
                        chunk=chunk,
                        principles=[],
                        skipped_concepts=[],
                        model_used="skipped",
                        timestamp=datetime.now().isoformat()
                    )
                    results.append(result)
                    progress.update(task, advance=1)
                    continue
                # Skip very short chapters
                if len(chunk.text) < min_chapter_length:
                    console.print(
                        f"  [dim]Skipping short chapter: {chunk.chapter_title}[/dim]"
                    )
                    progress.update(task, advance=1)
                    continue
                
                if dry_run:
                    # In dry run, create a mock result
                    console.print(
                        f"  [dim]Would process: '{chunk.chapter_title}' "
                        f"(pages {chunk.start_page}-{chunk.end_page}, "
                        f"{len(chunk.text)} chars)[/dim]"
                    )
                    result = ExtractionResult(
                        chunk=chunk,
                        principles=[],
                        skipped_concepts=[],
                        model_used="dry-run",
                        timestamp=datetime.now().isoformat()
                    )
                else:
                    # Check for checkpoint first
                    checkpoint_principles = None
                    if isinstance(self.model, GeminiExtractor):
                        checkpoint_principles = self.model.load_checkpoint(book_id, chunk.chapter_number)
                    
                    if checkpoint_principles is not None:
                        # Use cached results
                        console.print(
                            f"  [dim]Using cached results for '{chunk.chapter_title}': "
                            f"[green]{len(checkpoint_principles)} principles[/green][/dim]"
                        )
                        result = ExtractionResult(
                            chunk=chunk,
                            principles=checkpoint_principles,
                            skipped_concepts=[],
                            model_used=self.model.model_name,
                            timestamp=datetime.now().isoformat()
                        )
                    else:
                        # Extract principles from chunk
                        result = self.extract_from_chunk(chunk, book_id)
                        
                        # Save checkpoint
                        if isinstance(self.model, GeminiExtractor) and result.principles:
                            self.model.save_checkpoint(book_id, chunk.chapter_number, result.principles)
                        
                        if result.principles:
                            console.print(
                                f"  Chapter '{chunk.chapter_title}': "
                                f"[green]{len(result.principles)} principles[/green]"
                            )
                        else:
                            console.print(
                                f"  Chapter '{chunk.chapter_title}': "
                                f"[yellow]No principles found[/yellow]"
                            )
                
                results.append(result)
                progress.update(task, advance=1)
                
                # Rate limiting is enforced in the model wrapper
        
        processor.close()
        return results
    
    def extract_from_chunk(
        self,
        chunk: ChapterChunk,
        book_id: str
    ) -> ExtractionResult:
        """
        Extract principles from a single chapter chunk.
        
        Args:
            chunk: ChapterChunk to process
            book_id: Book identifier
            
        Returns:
            ExtractionResult with principles and metadata
        """
        # Build chapter metadata with book info from config
        book_config = BOOKS.get(book_id, {})
        chapter_metadata = {
            "book": book_config.get("title", chunk.book_id),
            "author": book_config.get("author", ""),
            "chapter_number": chunk.chapter_number,
            "chapter_title": chunk.chapter_title,
            "start_page": chunk.start_page,
            "end_page": chunk.end_page
        }
        
        try:
            # Extract principles using the model
            principles = self.model.extract_principles(
                self.system_prompt,
                chunk.text,
                chapter_metadata,
                user_prompt_template=self.user_prompt_template
            )
            
            # Log extraction summary
            if principles:
                console.print(
                    f"  [green]✓ Extracted {len(principles)} principle(s) from "
                    f"'{chunk.chapter_title}'[/green]"
                )
            else:
                console.print(
                    f"  [dim]No principles extracted from '{chunk.chapter_title}'[/dim]"
                )
        except Exception as e:
            console.print(f"  [red]Error extracting from chunk '{chunk.chapter_title}': {e}[/red]")
            import traceback
            logger = get_logger(__name__)
            logger.error(f"Extraction error for chunk {chunk.chapter_number}: {e}")
            logger.debug(traceback.format_exc())
            principles = []
        
        return ExtractionResult(
            chunk=chunk,
            principles=principles,
            skipped_concepts=[],
            model_used=self.model.model_name,
            timestamp=datetime.now().isoformat()
        )

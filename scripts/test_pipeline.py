"""Test script for dry-run testing of the pipeline."""

import sys
from pathlib import Path
from rich.console import Console

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import BOOKS, BOOKS_DIR
from src.pdf_processor import PDFProcessor
from src.chunker import Chunker
from src.extractor import PrincipleExtractor

console = Console()


def test_pdf_processing(book_id: str = "cialdini"):
    """Test PDF processing and chapter detection."""
    console.print(f"\n[bold blue]Testing PDF Processing: {book_id}[/bold blue]")
    
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return False
    
    book_config = BOOKS[book_id]
    pdf_path = BOOKS_DIR / book_config['file']
    
    if not pdf_path.exists():
        console.print(f"[red]Book not found: {pdf_path}[/red]")
        return False
    
    try:
        processor = PDFProcessor(pdf_path)
        pages = processor.extract_all_pages()
        console.print(f"  ✓ Extracted {len(pages)} pages")
        
        chapters = processor.get_chapters()
        console.print(f"  ✓ Detected {len(chapters)} chapters")
        
        # Show first few chapters
        for i, chapter in enumerate(chapters[:3]):
            console.print(
                f"    Chapter {i+1}: {chapter.get('title', 'Unknown')} "
                f"(pages {chapter['start_page']}-{chapter['end_page']})"
            )
        
        processor.close()
        return True
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        return False


def test_chunking(book_id: str = "cialdini"):
    """Test chunking logic."""
    console.print(f"\n[bold blue]Testing Chunking: {book_id}[/bold blue]")
    
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return False
    
    book_config = BOOKS[book_id]
    pdf_path = BOOKS_DIR / book_config['file']
    
    if not pdf_path.exists():
        console.print(f"[red]Book not found: {pdf_path}[/red]")
        return False
    
    try:
        processor = PDFProcessor(pdf_path)
        processor.extract_all_pages()
        
        chunker = Chunker(processor)
        chunks = chunker.create_chunks(book_id)
        console.print(f"  ✓ Created {len(chunks)} chunks")
        
        # Show first chunk info
        if chunks:
            first_chunk = chunks[0]
            console.print(
                f"    First chunk: {first_chunk.chapter_title} "
                f"({len(first_chunk.text)} chars, "
                f"pages {first_chunk.start_page}-{first_chunk.end_page})"
            )
        
        processor.close()
        return True
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        return False


def test_extractor_dry_run(book_id: str = "cialdini", max_chapters: int = 1):
    """Test extractor in dry-run mode."""
    console.print(f"\n[bold blue]Testing Extractor (Dry Run): {book_id}[/bold blue]")
    
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return False
    
    book_config = BOOKS[book_id]
    pdf_path = BOOKS_DIR / book_config['file']
    
    if not pdf_path.exists():
        console.print(f"[red]Book not found: {pdf_path}[/red]")
        return False
    
    try:
        extractor = PrincipleExtractor()
        results = extractor.extract_from_book(
            book_id=book_id,
            pdf_path=pdf_path,
            min_chapter_length=1000,
            dry_run=True,
            max_chapters=max_chapters
        )
        
        console.print(f"  ✓ Dry run completed: {len(results)} chapters would be processed")
        return True
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        return False


def main():
    """Run all tests."""
    console.print("[bold]Pipeline Test Suite[/bold]")
    console.print("=" * 50)
    
    book_id = "cialdini"  # Test with Cialdini book
    
    results = []
    results.append(("PDF Processing", test_pdf_processing(book_id)))
    results.append(("Chunking", test_chunking(book_id)))
    results.append(("Extractor Dry Run", test_extractor_dry_run(book_id, max_chapters=1)))
    
    console.print("\n[bold]Test Results:[/bold]")
    for test_name, passed in results:
        status = "[green]✓ PASS[/green]" if passed else "[red]✗ FAIL[/red]"
        console.print(f"  {test_name}: {status}")
    
    all_passed = all(r[1] for r in results)
    if all_passed:
        console.print("\n[bold green]All tests passed![/bold green]")
    else:
        console.print("\n[bold red]Some tests failed[/bold red]")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())


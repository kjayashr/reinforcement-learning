"""Extract text from PDFs and save to extracted_text/ directory."""

import json
from pathlib import Path
from rich.console import Console
from rich.progress import Progress
import argparse

from src.pdf_processor import PDFProcessor
from src.config import BOOKS, EXTRACTED_TEXT_DIR

console = Console()


def extract_text(book_id: str, save_pages: bool = True) -> dict:
    """
    Extract text from a book PDF.
    
    Args:
        book_id: Book identifier
        save_pages: Whether to save individual page texts
        
    Returns:
        Dictionary with extraction metadata
    """
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return {}
    
    book_config = BOOKS[book_id]
    pdf_path = BOOKS_DIR / book_config['file']
    
    if not pdf_path.exists():
        console.print(f"[red]Book not found: {pdf_path}[/red]")
        return {}
    
    console.print(f"\n[bold blue]Extracting text from: {book_config['title']}[/bold blue]")
    
    # Process PDF
    processor = PDFProcessor(pdf_path)
    with Progress() as progress:
        pages = processor.extract_all_pages(progress)
    
    # Get chapters
    chapters = processor.get_chapters()
    
    # Prepare output
    output_dir = EXTRACTED_TEXT_DIR / book_id
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Save page-by-page text if requested
    if save_pages:
        pages_data = []
        for page in pages:
            pages_data.append({
                "page_num": page.page_num,
                "text": page.text,
                "is_chapter_start": page.is_chapter_start,
                "chapter_title": page.chapter_title
            })
        
        pages_file = output_dir / "pages.json"
        with open(pages_file, 'w', encoding='utf-8') as f:
            json.dump(pages_data, f, indent=2, ensure_ascii=False)
        console.print(f"  Saved {len(pages)} pages to {pages_file}")
    
    # Save chapter structure
    chapters_file = output_dir / "chapters.json"
    with open(chapters_file, 'w', encoding='utf-8') as f:
        json.dump(chapters, f, indent=2, ensure_ascii=False)
    console.print(f"  Saved {len(chapters)} chapters to {chapters_file}")
    
    # Save full text
    full_text = "\n\n".join([f"[Page {p.page_num}]\n{p.text}" for p in pages])
    full_text_file = output_dir / "full_text.txt"
    with open(full_text_file, 'w', encoding='utf-8') as f:
        f.write(full_text)
    console.print(f"  Saved full text to {full_text_file}")
    
    # Save chapter texts individually
    chapters_dir = output_dir / "chapters"
    chapters_dir.mkdir(exist_ok=True)
    
    for idx, chapter in enumerate(chapters):
        chapter_text = processor.get_chapter_text(
            chapter['start_page'],
            chapter['end_page']
        )
        chapter_file = chapters_dir / f"chapter_{idx + 1:02d}.txt"
        with open(chapter_file, 'w', encoding='utf-8') as f:
            f.write(chapter_text)
    
    console.print(f"  Saved {len(chapters)} chapter files to {chapters_dir}")
    
    processor.close()
    
    return {
        "book_id": book_id,
        "total_pages": len(pages),
        "total_chapters": len(chapters),
        "output_dir": str(output_dir)
    }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Extract text from PDF books")
    parser.add_argument(
        "--book",
        choices=list(BOOKS.keys()) + ["all"],
        default="all",
        help="Which book to process"
    )
    parser.add_argument(
        "--no-pages",
        action="store_true",
        help="Don't save individual page texts"
    )
    
    args = parser.parse_args()
    
    books_to_process = list(BOOKS.keys()) if args.book == "all" else [args.book]
    
    for book_id in books_to_process:
        result = extract_text(book_id, save_pages=not args.no_pages)
        if result:
            console.print(f"\n[green]✓ Extraction complete for {book_id}[/green]")
    
    console.print("\n[bold green]All extractions complete![/bold green]")


if __name__ == "__main__":
    main()


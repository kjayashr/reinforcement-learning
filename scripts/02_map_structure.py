"""Map chapter structure from extracted text."""

import json
from pathlib import Path
from rich.console import Console
from rich.table import Table
import argparse

from src.config import BOOKS, EXTRACTED_TEXT_DIR

console = Console()


def map_structure(book_id: str) -> dict:
    """
    Map chapter structure for a book.
    
    Args:
        book_id: Book identifier
        
    Returns:
        Structure mapping dictionary
    """
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return {}
    
    extracted_dir = EXTRACTED_TEXT_DIR / book_id
    chapters_file = extracted_dir / "chapters.json"
    
    if not chapters_file.exists():
        console.print(f"[yellow]Chapters file not found. Run 01_extract_text.py first.[/yellow]")
        return {}
    
    with open(chapters_file, 'r', encoding='utf-8') as f:
        chapters = json.load(f)
    
    # Display structure
    table = Table(title=f"Chapter Structure: {BOOKS[book_id]['title']}")
    table.add_column("Chapter", style="cyan")
    table.add_column("Title", style="green")
    table.add_column("Pages", justify="right")
    table.add_column("Length", justify="right")
    
    for idx, chapter in enumerate(chapters):
        page_range = f"{chapter['start_page']}-{chapter['end_page']}"
        length = chapter['end_page'] - chapter['start_page'] + 1
        title = chapter.get('title', f"Chapter {idx + 1}")
        
        table.add_row(
            str(idx + 1),
            title[:50] + "..." if len(title) > 50 else title,
            page_range,
            f"{length} pages"
        )
    
    console.print(table)
    
    # Save structure mapping
    structure = {
        "book_id": book_id,
        "book_title": BOOKS[book_id]['title'],
        "book_author": BOOKS[book_id]['author'],
        "chapters": chapters,
        "total_chapters": len(chapters),
        "total_pages": chapters[-1]['end_page'] if chapters else 0
    }
    
    structure_file = extracted_dir / "structure.json"
    with open(structure_file, 'w', encoding='utf-8') as f:
        json.dump(structure, f, indent=2, ensure_ascii=False)
    
    console.print(f"\n[green]Structure mapping saved to {structure_file}[/green]")
    
    return structure


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Map chapter structure")
    parser.add_argument(
        "--book",
        choices=list(BOOKS.keys()) + ["all"],
        default="all",
        help="Which book to process"
    )
    
    args = parser.parse_args()
    
    books_to_process = list(BOOKS.keys()) if args.book == "all" else [args.book]
    
    for book_id in books_to_process:
        structure = map_structure(book_id)
        if structure:
            console.print(f"\n[green]✓ Structure mapped for {book_id}[/green]")
    
    console.print("\n[bold green]Structure mapping complete![/bold green]")


if __name__ == "__main__":
    main()


"""Main principle extraction script."""

import os
from pathlib import Path
from datetime import datetime
import yaml
from rich.console import Console
from rich.progress import Progress
from dotenv import load_dotenv

from src.extractor import PrincipleExtractor
from src.schemas.principle import Principle
from src.config import BOOKS, PRINCIPLES_DIR, BOOKS_DIR

load_dotenv()
console = Console()


def extract_book(book_id: str, dry_run: bool = False, max_chapters: int = None) -> list[Principle]:
    """
    Extract all principles from a single book.
    
    Args:
        book_id: Book identifier
        dry_run: If True, skip API calls and just show what would be processed
        max_chapters: Limit number of chapters to process (for testing)
    """
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return []
    
    book_config = BOOKS[book_id]
    pdf_path = BOOKS_DIR / book_config['file']
    
    if not pdf_path.exists():
        console.print(f"[red]Book not found: {pdf_path}[/red]")
        return []
    
    if dry_run:
        console.print(f"\n[bold yellow]DRY RUN MODE - No API calls will be made[/bold yellow]")
    
    console.print(f"\n[bold blue]Processing: {book_config['title']}[/bold blue]")
    
    # Initialize extractor
    extractor = PrincipleExtractor()
    
    # Extract principles using the extractor module
    results = extractor.extract_from_book(
        book_id=book_id,
        pdf_path=pdf_path,
        min_chapter_length=1000,
        dry_run=dry_run,
        max_chapters=max_chapters
    )
    
    # Collect all principles
    all_principles = []
    for result in results:
        all_principles.extend(result.principles)
    
    if dry_run:
        console.print(f"\n[yellow]Dry run complete. Would process {len(results)} chapters.[/yellow]")
        return []
    
    return all_principles


def save_principles(book_id: str, principles: list[Principle]):
    """Save extracted principles to YAML."""
    
    PRINCIPLES_DIR.mkdir(parents=True, exist_ok=True)
    output_file = PRINCIPLES_DIR / f"{book_id}_principles.yaml"
    
    from src.config import EXTRACTION_MODEL
    
    data = {
        "book_id": book_id,
        "extracted_at": datetime.now().isoformat(),
        "model": EXTRACTION_MODEL,
        "principle_count": len(principles),
        "principles": [p.model_dump() for p in principles]
    }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    
    console.print(f"\n[green]Saved {len(principles)} principles to {output_file}[/green]")


def main():
    """Run extraction for all books."""
    
    import argparse
    parser = argparse.ArgumentParser(description="Extract persuasion principles from books")
    parser.add_argument(
        "--book", 
        choices=list(BOOKS.keys()) + ["all"], 
        default="all",
        help="Which book to process (default: all)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Dry run mode - no API calls, just show what would be processed"
    )
    parser.add_argument(
        "--max-chapters",
        type=int,
        default=None,
        help="Limit number of chapters to process (for testing)"
    )
    args = parser.parse_args()
    
    books_to_process = list(BOOKS.keys()) if args.book == "all" else [args.book]
    
    for book_id in books_to_process:
        principles = extract_book(book_id, dry_run=args.dry_run, max_chapters=args.max_chapters)
        if principles:
            save_principles(book_id, principles)
        elif not args.dry_run:
            console.print(f"[yellow]No principles extracted from {book_id}[/yellow]")
    
    console.print("\n[bold green]Extraction complete![/bold green]")


if __name__ == "__main__":
    main()


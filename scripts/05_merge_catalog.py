"""Merge all extracted principles into a single catalog."""

import yaml
from pathlib import Path
from datetime import datetime
from rich.console import Console
from rich.table import Table
import argparse

from src.config import BOOKS, PRINCIPLES_DIR

console = Console()


def merge_catalog(use_validated: bool = True) -> dict:
    """
    Merge all principle files into a single catalog.
    
    Args:
        use_validated: Use validated files if available
        
    Returns:
        Merged catalog dictionary
    """
    console.print("\n[bold blue]Merging principle catalog...[/bold blue]")
    
    all_principles = []
    book_stats = {}
    
    for book_id in BOOKS.keys():
        # Try validated first if requested
        if use_validated:
            principles_file = PRINCIPLES_DIR / f"{book_id}_principles_validated.yaml"
            if not principles_file.exists():
                principles_file = PRINCIPLES_DIR / f"{book_id}_principles.yaml"
        else:
            principles_file = PRINCIPLES_DIR / f"{book_id}_principles.yaml"
        
        if not principles_file.exists():
            console.print(f"[yellow]Skipping {book_id}: file not found[/yellow]")
            continue
        
        with open(principles_file, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        principles = data.get('principles', [])
        all_principles.extend(principles)
        
        book_stats[book_id] = {
            "count": len(principles),
            "title": BOOKS[book_id]['title']
        }
        
        console.print(f"  {book_id}: {len(principles)} principles")
    
    # Sort by book, then by page number
    all_principles.sort(key=lambda p: (
        p.get('source', {}).get('book', ''),
        p.get('source', {}).get('page', 0)
    ))
    
    # Create catalog
    catalog = {
        "catalog_version": "1.0",
        "created_at": datetime.now().isoformat(),
        "total_principles": len(all_principles),
        "books": {
            book_id: {
                "title": stats['title'],
                "principle_count": stats['count']
            }
            for book_id, stats in book_stats.items()
        },
        "principles": all_principles
    }
    
    # Save catalog
    catalog_file = PRINCIPLES_DIR / "principle_catalog.yaml"
    with open(catalog_file, 'w', encoding='utf-8') as f:
        yaml.dump(catalog, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    
    console.print(f"\n[green]Catalog saved to {catalog_file}[/green]")
    
    # Display summary
    table = Table(title="Principle Catalog Summary")
    table.add_column("Book", style="cyan")
    table.add_column("Title", style="green")
    table.add_column("Principles", justify="right")
    
    for book_id, stats in book_stats.items():
        table.add_row(
            book_id,
            stats['title'],
            str(stats['count'])
        )
    
    table.add_row("", "[bold]TOTAL[/bold]", f"[bold]{len(all_principles)}[/bold]")
    console.print(table)
    
    return catalog


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Merge all principles into catalog")
    parser.add_argument(
        "--use-raw",
        action="store_true",
        help="Use raw extraction files instead of validated"
    )
    
    args = parser.parse_args()
    
    catalog = merge_catalog(use_validated=not args.use_raw)
    
    if catalog:
        console.print("\n[bold green]Catalog merge complete![/bold green]")
        console.print(f"\nTotal principles in catalog: {catalog['total_principles']}")


if __name__ == "__main__":
    main()


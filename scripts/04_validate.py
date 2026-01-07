"""Validate extracted principles for quality and accuracy."""

import yaml
from pathlib import Path
from rich.console import Console
import argparse

from src.validator import PrincipleValidator
from src.schemas.principle import Principle
from src.config import BOOKS, PRINCIPLES_DIR, CONFIDENCE_THRESHOLD

console = Console()


def validate_principles(book_id: str, threshold: float = None) -> dict:
    """
    Validate principles for a book.
    
    Args:
        book_id: Book identifier
        threshold: Confidence threshold (defaults to config)
        
    Returns:
        Validation summary
    """
    if book_id not in BOOKS:
        console.print(f"[red]Unknown book: {book_id}[/red]")
        return {}
    
    principles_file = PRINCIPLES_DIR / f"{book_id}_principles.yaml"
    
    if not principles_file.exists():
        console.print(f"[yellow]Principles file not found: {principles_file}[/yellow]")
        console.print("[yellow]Run 03_extract_principles.py first.[/yellow]")
        return {}
    
    console.print(f"\n[bold blue]Validating principles from: {BOOKS[book_id]['title']}[/bold blue]")
    
    # Load principles
    with open(principles_file, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
    
    principles = [Principle.model_validate(p) for p in data.get('principles', [])]
    console.print(f"Loaded {len(principles)} principles")
    
    # Initialize validator
    validator = PrincipleValidator()
    
    # Validate (basic validation if no Claude API)
    validation_results = validator.validate_batch(principles)
    
    # Filter by confidence
    threshold = threshold or CONFIDENCE_THRESHOLD
    filtered = validator.filter_by_confidence(principles, validation_results, threshold)
    
    # Print summary
    console.print(f"\n[bold]Validation Results:[/bold]")
    console.print(f"  Total principles: {len(principles)}")
    console.print(f"  Valid (confidence >= {threshold}): {len(filtered)}")
    console.print(f"  Filtered out: {len(principles) - len(filtered)}")
    
    validator.print_validation_summary(validation_results)
    
    # Save validated principles
    if filtered:
        validated_file = PRINCIPLES_DIR / f"{book_id}_principles_validated.yaml"
        validated_data = {
            "book_id": book_id,
            "validated_at": data.get('extracted_at', ''),
            "model": data.get('model', ''),
            "validation_threshold": threshold,
            "original_count": len(principles),
            "validated_count": len(filtered),
            "principles": [p.model_dump() for p in filtered]
        }
        
        with open(validated_file, 'w', encoding='utf-8') as f:
            yaml.dump(validated_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        
        console.print(f"\n[green]Validated principles saved to {validated_file}[/green]")
    
    return {
        "book_id": book_id,
        "total": len(principles),
        "validated": len(filtered),
        "filtered": len(principles) - len(filtered)
    }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Validate extracted principles")
    parser.add_argument(
        "--book",
        choices=list(BOOKS.keys()) + ["all"],
        default="all",
        help="Which book to validate"
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Confidence threshold (defaults to config)"
    )
    
    args = parser.parse_args()
    
    books_to_process = list(BOOKS.keys()) if args.book == "all" else [args.book]
    
    for book_id in books_to_process:
        result = validate_principles(book_id, args.threshold)
        if result:
            console.print(f"\n[green]✓ Validation complete for {book_id}[/green]")
    
    console.print("\n[bold green]Validation complete![/bold green]")


if __name__ == "__main__":
    main()


"""Quality checks and validation for extracted principles."""

from typing import List, Dict, Optional
from rich.console import Console
from rich.progress import Progress
from rich.table import Table

from .schemas.principle import Principle
from .models.claude import ClaudeValidator
from .models.base import BaseModelWrapper
from .config import CONFIDENCE_THRESHOLD, ANTHROPIC_API_KEY

console = Console()


class PrincipleValidator:
    """Validates extracted principles for quality and accuracy."""
    
    def __init__(self, validator_model: Optional[BaseModelWrapper] = None):
        """
        Initialize validator.
        
        Args:
            validator_model: Optional custom validator (defaults to Claude if available)
        """
        if validator_model:
            self.validator = validator_model
        elif ANTHROPIC_API_KEY:
            try:
                self.validator = ClaudeValidator()
            except Exception as e:
                console.print(f"[yellow]Claude validator unavailable: {e}[/yellow]")
                self.validator = None
        else:
            self.validator = None
            console.print("[yellow]No validator available (ANTHROPIC_API_KEY not set)[/yellow]")
    
    def validate_principle(
        self,
        principle: Principle,
        source_text: str
    ) -> Dict:
        """
        Validate a single principle.
        
        Args:
            principle: Principle to validate
            source_text: Source text from the book
            
        Returns:
            Validation result dictionary
        """
        if not self.validator:
            # Basic validation without LLM
            return self._basic_validation(principle, source_text)
        
        try:
            return self.validator.validate_principle(principle, source_text)
        except Exception as e:
            console.print(f"[red]Validation error: {e}[/red]")
            return self._basic_validation(principle, source_text)
    
    def _basic_validation(self, principle: Principle, source_text: str = "") -> Dict:
        """Basic validation without LLM."""
        issues = []
        warnings = []
        
        # Check required fields
        if not principle.source.page or principle.source.page < 1:
            issues.append("Missing or invalid page number")
        
        if len(principle.definition) < 50:
            issues.append(f"Definition too short ({len(principle.definition)} chars, min 50)")
        elif len(principle.definition) > 500:
            warnings.append(f"Definition very long ({len(principle.definition)} chars)")
        
        if len(principle.triggers) < 2:
            issues.append(f"Too few triggers ({len(principle.triggers)}, min 2)")
        
        if len(principle.signals) < 3:
            issues.append(f"Too few signals ({len(principle.signals)}, min 3)")
        elif len(principle.signals) > 7:
            warnings.append(f"Many signals ({len(principle.signals)}, typical 3-7)")
        
        if len(principle.intervention) < 30:
            issues.append(f"Intervention too short ({len(principle.intervention)} chars, min 30)")
        
        if len(principle.mechanism) < 30:
            issues.append(f"Mechanism too short ({len(principle.mechanism)} chars, min 30)")
        
        if len(principle.example_response) < 20:
            issues.append(f"Example response too short ({len(principle.example_response)} chars, min 20)")
        
        # Check principle_id format
        import re
        if not re.match(r'^[a-z]+_[a-z_]+_\d{2}$', principle.principle_id):
            issues.append(f"Invalid principle_id format: {principle.principle_id}")
        
        # Check if page number appears in source text (if provided)
        page_plausible = principle.source.page > 0
        if source_text and principle.source.page > 0:
            # Look for page markers in text
            page_markers = re.findall(r'\[Page\s+(\d+)\]', source_text)
            if page_markers:
                page_numbers = [int(p) for p in page_markers]
                if principle.source.page not in page_numbers:
                    # Check if it's close (within 2 pages)
                    min_page, max_page = min(page_numbers), max(page_numbers)
                    if not (min_page - 2 <= principle.source.page <= max_page + 2):
                        warnings.append(
                            f"Page {principle.source.page} not found in text "
                            f"(range: {min_page}-{max_page})"
                        )
        
        # Calculate confidence
        confidence = 0.8 if not issues else max(0.3, 0.8 - len(issues) * 0.15 - len(warnings) * 0.05)
        
        all_issues = issues + warnings
        
        return {
            "definition_verified": len(issues) == 0 and len(principle.definition) >= 50,
            "mechanism_grounded": True,  # Can't verify without LLM
            "page_plausible": page_plausible,
            "overall_valid": len(issues) == 0,
            "issues": all_issues,
            "confidence": confidence
        }
    
    def validate_batch(
        self,
        principles: List[Principle],
        source_texts: Optional[Dict[int, str]] = None
    ) -> List[Dict]:
        """
        Validate a batch of principles.
        
        Args:
            principles: List of principles to validate
            source_texts: Optional dict mapping page numbers to source text
            
        Returns:
            List of validation results
        """
        results = []
        
        with Progress(console=console) as progress:
            task = progress.add_task(
                "Validating principles...",
                total=len(principles)
            )
            
            for principle in principles:
                # Get source text if available
                source_text = ""
                if source_texts and principle.source.page in source_texts:
                    source_text = source_texts[principle.source.page]
                
                result = self.validate_principle(principle, source_text)
                result["principle_id"] = principle.principle_id
                results.append(result)
                
                progress.update(task, advance=1)
        
        return results
    
    def filter_by_confidence(
        self,
        principles: List[Principle],
        validation_results: List[Dict],
        threshold: float = None
    ) -> List[Principle]:
        """
        Filter principles by validation confidence.
        
        Args:
            principles: List of principles
            validation_results: Validation results
            threshold: Confidence threshold (defaults to config value)
            
        Returns:
            Filtered list of principles
        """
        threshold = threshold or CONFIDENCE_THRESHOLD
        
        filtered = []
        for principle, result in zip(principles, validation_results):
            confidence = result.get("confidence", 0.0)
            if confidence >= threshold and result.get("overall_valid", False):
                principle.extraction_confidence = confidence
                filtered.append(principle)
            else:
                console.print(
                    f"  [dim]Filtered out {principle.principle_id} "
                    f"(confidence: {confidence:.2f})[/dim]"
                )
        
        return filtered
    
    def print_validation_summary(self, results: List[Dict]):
        """Print a summary table of validation results."""
        table = Table(title="Validation Summary")
        table.add_column("Principle ID", style="cyan")
        table.add_column("Valid", justify="center")
        table.add_column("Confidence", justify="right")
        table.add_column("Issues", style="yellow")
        
        for result in results:
            valid = "✓" if result.get("overall_valid", False) else "✗"
            confidence = result.get("confidence", 0.0)
            issues = ", ".join(result.get("issues", [])) or "None"
            
            table.add_row(
                result.get("principle_id", "unknown"),
                valid,
                f"{confidence:.2f}",
                issues
            )
        
        console.print(table)


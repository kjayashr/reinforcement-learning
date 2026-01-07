"""Abstract base interface for LLM model wrappers."""

from abc import ABC, abstractmethod
from typing import Optional
from ..schemas.principle import Principle


class BaseModelWrapper(ABC):
    """Base class for LLM API wrappers."""
    
    def __init__(self, model_name: str):
        self.model_name = model_name
    
    @abstractmethod
    def extract_principles(
        self,
        system_prompt: str,
        chapter_text: str,
        chapter_metadata: dict,
        user_prompt_template: Optional[str] = None
    ) -> list[Principle]:
        """Extract principles from a chapter chunk."""
        pass
    
    @abstractmethod
    def validate_principle(
        self,
        principle: Principle,
        source_text: str
    ) -> dict:
        """Validate a principle against source text."""
        pass


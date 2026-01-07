"""Pydantic schemas for principle extraction."""

from pydantic import BaseModel, Field, field_validator
from typing import Optional
from enum import Enum


class TriggerType(str, Enum):
    PRICE_OBJECTION = "price_objection"
    STALLING = "stalling"
    PAIN_EXPRESSED = "pain_expressed"
    COMPETITOR_MENTION = "competitor_mention"
    FEATURE_QUESTION = "feature_question"
    TRUST_DEFICIT = "trust_deficit"
    AUTHORITY_QUESTION = "authority_question"
    URGENCY_ABSENT = "urgency_absent"
    COMMITMENT_HESITATION = "commitment_hesitation"
    INFORMATION_OVERLOAD = "information_overload"
    RELATIONSHIP_BUILDING = "relationship_building"
    NEGOTIATION_ACTIVE = "negotiation_active"
    CLOSE_ATTEMPT = "close_attempt"
    OBJECTION_UNSPOKEN = "objection_unspoken"
    POSITIVE_SIGNAL = "positive_signal"


class Source(BaseModel):
    """Citation information for a principle."""
    book: str
    author: str
    chapter: int | str
    page: int = Field(ge=1)
    page_range: Optional[str] = None
    
    @field_validator('page_range')
    @classmethod
    def validate_page_range(cls, v):
        if v and '-' not in v:
            raise ValueError('page_range must be in format "start-end"')
        return v


class Principle(BaseModel):
    """A single persuasion principle extracted from a book."""
    
    principle_id: str = Field(
        pattern=r'^[a-z]+_[a-z_]+_\d{2}$',
        description="Format: authorname_concept_number"
    )
    name: str = Field(min_length=2, max_length=50)
    source: Source
    
    definition: str = Field(
        min_length=50,
        max_length=500,
        description="1-3 sentences explaining the principle"
    )
    
    triggers: list[str] = Field(
        min_length=2,
        description="Situation codes from taxonomy"
    )
    
    signals: list[str] = Field(
        min_length=3,
        max_length=7,
        description="Customer phrases that indicate this principle applies"
    )
    
    intervention: str = Field(
        min_length=30,
        description="How to apply this principle"
    )
    
    example_response: str = Field(
        min_length=20,
        max_length=300,
        description="Sample sales rep response"
    )
    
    mechanism: str = Field(
        min_length=30,
        description="Why this works psychologically (from the book)"
    )
    
    counter_indicators: list[str] = Field(
        default_factory=list,
        description="When NOT to use this principle"
    )
    
    related_principles: list[str] = Field(
        default_factory=list,
        description="Related principle_ids"
    )
    
    # Metadata
    extraction_confidence: Optional[float] = Field(
        default=None, ge=0.0, le=1.0
    )


class ChapterChunk(BaseModel):
    """A chapter or section of a book for processing."""
    book_id: str
    chapter_number: int | str
    chapter_title: str
    start_page: int
    end_page: int
    text: str
    is_excluded: bool = False
    overlap_pages_start: int = Field(default=0, description="Pages overlapped from previous chunk")
    overlap_pages_end: int = Field(default=0, description="Pages overlapped into next chunk")
    

class ExtractionResult(BaseModel):
    """Result of extracting principles from a chunk."""
    chunk: ChapterChunk
    principles: list[Principle]
    skipped_concepts: list[str] = Field(
        default_factory=list,
        description="Concepts found but skipped due to weak grounding"
    )
    model_used: str
    timestamp: str

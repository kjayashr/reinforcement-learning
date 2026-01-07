"""Claude API wrapper for validation."""

from anthropic import Anthropic
from tenacity import retry, stop_after_attempt, wait_exponential
import json
from typing import Optional

from ..schemas.principle import Principle
from ..config import ANTHROPIC_API_KEY, VALIDATION_MODEL, PROMPTS_DIR
from .base import BaseModelWrapper


class ClaudeValidator(BaseModelWrapper):
    """Wrapper for Claude API, primarily for validation."""
    
    def __init__(self, model_name: str = None):
        if not ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY not set in environment")
        super().__init__(model_name or VALIDATION_MODEL)
        self.client = Anthropic(api_key=ANTHROPIC_API_KEY)
        # Load validation system prompt from file
        validation_prompt_path = PROMPTS_DIR / "validation_system.txt"
        if validation_prompt_path.exists():
            self.system_prompt = validation_prompt_path.read_text()
        else:
            # Fallback to minimal prompt if file missing
            self.system_prompt = "You are validating extracted persuasion principles for accuracy and quality."
    
    def extract_principles(
        self,
        system_prompt: str,
        chapter_text: str,
        chapter_metadata: dict
    ) -> list[Principle]:
        """Extract principles using Claude (fallback option)."""
        # Claude can be used for extraction, but Gemini is preferred
        # This is a basic implementation
        raise NotImplementedError("Use Gemini for extraction. Claude is for validation.")
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=30))
    def validate_principle(
        self,
        principle: Principle,
        source_text: str
    ) -> dict:
        """Validate a principle against source text using Claude."""
        
        # Build user prompt with principle and source text
        user_prompt = f"""### Principle

{principle.model_dump_json(indent=2)}

### Source Text (from page {principle.source.page})

{source_text}

---

Validate this principle according to the validation criteria. Return the validation result as JSON only."""
        
        try:
            message = self.client.messages.create(
                model=self.model_name,
                max_tokens=1024,
                temperature=0.1,
                messages=[
                    {
                        "role": "system",
                        "content": self.system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ]
            )
            
            response_text = message.content[0].text.strip()
            
            # Remove markdown code blocks if present
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()
            
            return json.loads(response_text)
        except json.JSONDecodeError as e:
            print(f"Failed to parse Claude validation response: {e}")
            return {
                "definition_verified": False,
                "mechanism_grounded": False,
                "page_plausible": False,
                "triggers_signals_realistic": False,
                "overall_valid": False,
                "issues": [f"JSON parse error: {str(e)}"],
                "confidence": 0.0,
                "suggestions": []
            }
        except Exception as e:
            print(f"Error validating with Claude: {e}")
            return {
                "definition_verified": False,
                "mechanism_grounded": False,
                "page_plausible": False,
                "triggers_signals_realistic": False,
                "overall_valid": False,
                "issues": [f"Validation error: {str(e)}"],
                "confidence": 0.0,
                "suggestions": []
            }

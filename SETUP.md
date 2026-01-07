# Setup Guide

## Prerequisites

1. Python 3.11 or higher
2. Gemini API key (get from [Google AI Studio](https://makersuite.google.com/app/apikey))

## Installation

1. **Install dependencies:**
   ```bash
   pip install -e .
   ```

   Or use the Makefile:
   ```bash
   make setup
   ```

   Or install manually:
   ```bash
   pip install google-generativeai pymupdf pydantic pyyaml python-dotenv rich tenacity
   ```

2. **Set up environment variables:**
   Create a `.env` file in the project root (you can copy `.env.example`) with:
   ```bash
   # Primary extraction model
   GEMINI_API_KEY=your_gemini_api_key
   
   # Optional: For validation
   ANTHROPIC_API_KEY=your_anthropic_key
   
   # Settings
   EXTRACTION_MODEL=gemini-2.0-flash-exp
   VALIDATION_MODEL=claude-3-5-sonnet-20241022
   MAX_PRINCIPLES_PER_CHAPTER=8
   CONFIDENCE_THRESHOLD=0.7
   ```

3. **Verify books are in place:**
   - Check that PDFs are in `data/books/`:
     - `Influence  The psychology of Persuasion - Robert B.Cialdini.pdf`
     - `1 Kahneman-Thinking-Fast-Slow.pdf`
     - `1 Never Split the Difference.pdf`

## Usage

### Test the pipeline (dry-run, no API calls):
```bash
# Test PDF processing and chunking
python -m scripts.test_pipeline

# Test extraction with dry-run (first chapter only)
python -m scripts.03_extract_principles --book cialdini --dry-run --max-chapters 1
```

### Full pipeline:
```bash
# Step 1: Extract text from PDFs
python -m scripts.01_extract_text --book cialdini

# Step 2: Map chapter structure
python -m scripts.02_map_structure --book cialdini

# Step 3: Extract principles (with dry-run option for testing)
python -m scripts.03_extract_principles --book cialdini --max-chapters 1  # Test with 1 chapter
python -m scripts.03_extract_principles --book cialdini  # Full extraction

# Step 4: Validate principles
python -m scripts.04_validate --book cialdini

# Step 5: Merge catalog
python -m scripts.05_merge_catalog
```

### Extract principles from a single book:
```bash
python -m scripts.03_extract_principles --book cialdini
```

### Extract from all books:
```bash
python -m scripts.03_extract_principles --book all
```

### Available books:
- `cialdini` - Influence: The Psychology of Persuasion
- `kahneman` - Thinking, Fast and Slow
- `voss` - Never Split the Difference

## Output

Extracted principles will be saved to `data/principles/` as YAML files:
- `cialdini_principles.yaml`
- `kahneman_principles.yaml`
- `voss_principles.yaml`

## Troubleshooting

1. **API Key Error**: Make sure `GEMINI_API_KEY` is set in your `.env` file
2. **PDF Not Found**: Verify the PDF filenames match exactly (case-sensitive)
3. **Import Errors**: Make sure you've installed all dependencies
4. **Rate Limiting**: The script includes 1-second delays between chapters. If you hit rate limits, increase the delay in `scripts/03_extract_principles.py`

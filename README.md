# Persuasion Engine - Principle Extraction Pipeline

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![CI](https://github.com/yourusername/reinforcement-learning/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/reinforcement-learning/actions/workflows/ci.yml)

## What it is

Extracts structured persuasion principles from behavioral psychology books and produces a YAML catalog with exact citations. Current focus: Cialdini (Influence), Kahneman (Thinking, Fast and Slow), Voss (Never Split the Difference).

## Why it exists

Turns long-form behavioral science content into a cited, structured dataset for downstream sales coaching and training systems.

## Pipeline diagrams

### End-to-end flow

```mermaid
flowchart TD
    A[PDFs in data/books/] --> B[scripts/01_extract_text.py<br/>PDF Processing]
    B --> C[data/extracted_text/<book_id>/<br/>chapters.json + text files]
    C --> D[scripts/02_map_structure.py<br/>Structure Mapping]
    D --> E[data/extracted_text/<book_id>/<br/>structure.json]
    E --> F[scripts/03_extract_principles.py<br/>LLM Extraction]
    F --> G[data/principles/<br/><book_id>_principles.yaml]
    G --> H{Validation enabled?}
    H -- yes --> I[scripts/04_validate.py<br/>Quality Checks]
    I --> J[data/principles/<br/><book_id>_principles_validated.yaml]
    H -- no --> K[Skip validation]
    J --> L[scripts/05_merge_catalog.py<br/>Catalog Merge]
    K --> L
    L --> M[data/principles/<br/>principle_catalog.yaml]
    
    style A fill:#e1f5ff
    style M fill:#d4edda
    style F fill:#fff3cd
    style I fill:#f8d7da
```

### Component architecture

```mermaid
graph TB
    subgraph "Scripts Layer"
        S1[01_extract_text.py]
        S2[02_map_structure.py]
        S3[03_extract_principles.py]
        S4[04_validate.py]
        S5[05_merge_catalog.py]
    end
    
    subgraph "Core Library (src/)"
        PDF[PDFProcessor<br/>Text extraction,<br/>chapter detection]
        CHUNK[Chunker<br/>Chapter chunking,<br/>overlap handling]
        EXT[PrincipleExtractor<br/>Orchestration]
        VAL[PrincipleValidator<br/>Quality checks]
    end
    
    subgraph "Model Layer"
        GEM[GeminiExtractor<br/>Primary extraction]
        CLAUDE[ClaudeValidator<br/>Optional validation]
    end
    
    subgraph "Data Layer"
        SCHEMA[Schemas<br/>Principle, ChapterChunk]
        CONFIG[Config<br/>Book settings,<br/>API keys]
    end
    
    S1 --> PDF
    S2 --> PDF
    S3 --> EXT
    S4 --> VAL
    S5 --> SCHEMA
    
    EXT --> CHUNK
    EXT --> GEM
    CHUNK --> PDF
    VAL --> CLAUDE
    VAL --> SCHEMA
    EXT --> SCHEMA
    GEM --> CONFIG
    CLAUDE --> CONFIG
    
    style EXT fill:#fff3cd
    style GEM fill:#d1ecf1
    style CLAUDE fill:#f8d7da
```

### Extraction and validation loop

```mermaid
flowchart LR
    A[Chapter Chunk] --> B[System Prompt<br/>extraction_system.txt]
    A --> C[User Prompt Template<br/>extraction_user.txt]
    B --> D[LLM Extraction Model<br/>Gemini 2.0 Flash]
    C --> D
    D --> E[Extracted Principles<br/>+ Citations]
    E --> F{Validation<br/>configured?}
    F -- no --> G[Save YAML<br/>data/principles/]
    F -- yes --> H[Validation Model<br/>Claude 3.5 Sonnet]
    H --> I[Confidence Score<br/>+ Fixes]
    I --> J{Confidence<br/>>= threshold?}
    J -- yes --> G
    J -- no --> K[Filtered Out]
    
    style D fill:#d1ecf1
    style H fill:#f8d7da
    style G fill:#d4edda
    style K fill:#f5c6cb
```

### PDF processing and chunking flow

```mermaid
flowchart TD
    A[PDF File] --> B[PDFProcessor<br/>Extract pages]
    B --> C[Page-level Processing<br/>- Multi-column detection<br/>- Header/footer removal<br/>- Encoding cleanup]
    C --> D[Chapter Detection<br/>Pattern matching]
    D --> E{Chapters<br/>found?}
    E -- yes --> F[Chunker<br/>Create ChapterChunks]
    E -- no --> G[Fixed-size Chunking<br/>Fallback mode]
    F --> H[Apply Overlap<br/>2 pages at boundaries]
    G --> H
    H --> I[Filter Short Chapters<br/>min_chapter_length]
    I --> J[Mark Front/Back Matter<br/>Based on config]
    J --> K[Validate Coverage<br/>Check gaps/overlaps]
    K --> L[ChapterChunk List<br/>Ready for extraction]
    
    style B fill:#e1f5ff
    style F fill:#fff3cd
    style K fill:#d4edda
```

### Principle data structure

```mermaid
classDiagram
    class Principle {
        +str principle_id
        +str name
        +Source source
        +str definition
        +list[str] triggers
        +list[str] signals
        +str intervention
        +str example_response
        +str mechanism
        +list[str] counter_indicators
        +list[str] related_principles
        +float extraction_confidence
    }
    
    class Source {
        +str book
        +str author
        +int|str chapter
        +int page
        +str page_range
    }
    
    class ChapterChunk {
        +str book_id
        +int|str chapter_number
        +str chapter_title
        +int start_page
        +int end_page
        +str text
        +bool is_excluded
        +int overlap_pages_start
        +int overlap_pages_end
    }
    
    class ExtractionResult {
        +ChapterChunk chunk
        +list[Principle] principles
        +list[str] skipped_concepts
        +str model_used
        +str timestamp
    }
    
    Principle --> Source : contains
    ExtractionResult --> ChapterChunk : contains
    ExtractionResult --> Principle : contains multiple
```

## Quickstart

```bash
# Clone the repository
git clone https://github.com/yourusername/reinforcement-learning.git
cd reinforcement-learning

# Install dependencies
pip install -e .[dev]

# Set up environment variables
cp .env.example .env
# Edit .env and add your API keys

# Test the pipeline (dry-run, no API calls)
python -m scripts.test_pipeline
python -m scripts.03_extract_principles --book cialdini --dry-run --max-chapters 1
```

## Configuration

Environment variables (see `.env.example`):

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | yes | none | Primary extraction model API key |
| `ANTHROPIC_API_KEY` | no | none | Optional validation model API key |
| `EXTRACTION_MODEL` | no | `gemini-2.0-flash-exp` | Extraction model name |
| `VALIDATION_MODEL` | no | `claude-3-5-sonnet-20241022` | Validation model name |
| `MAX_PRINCIPLES_PER_CHAPTER` | no | `8` | Upper bound per chapter |
| `CONFIDENCE_THRESHOLD` | no | `0.7` | Minimum confidence for validation |
| `GEMINI_RATE_LIMIT_DELAY` | no | `4.0` | Seconds between requests |
| `GEMINI_REQUEST_TIMEOUT` | no | `90` | Request timeout in seconds |
| `GEMINI_MAX_RETRIES` | no | `3` | Retry count on errors |

## Common errors and fixes

### API Key Errors
- `GEMINI_API_KEY not set` -> Copy `.env.example` to `.env` and add your API keys.
- `ANTHROPIC_API_KEY not set` -> This is optional; only needed if using validation step.

### File Not Found Errors
- `PDF Not Found` -> Verify PDF filenames in `data/books/` exactly match entries in `src/config.py` (case-sensitive).
- `Module not found` -> Run `pip install -e .[dev]` to install dependencies.

### Rate Limiting
- `Rate limit exceeded` -> Increase `GEMINI_RATE_LIMIT_DELAY` in `.env` (default: 4.0 seconds).
- For high-volume runs, consider using `--max-chapters` flag to process incrementally.

### Import Errors
- `ImportError: No module named 'X'` -> Reinstall dependencies: `pip install -e .[dev]`.
- If using virtual environment, ensure it's activated before installation.

### PDF Processing Issues
- `PDF is password-protected` -> The PDF requires a password; update `pdf_processor.py` to handle encrypted PDFs.
- `Empty extraction results` -> Check that PDFs contain extractable text (not just images).

## Project structure

```
reinforcement-learning/
├── data/                         # Local input/output data (gitignored)
├── docs/                         # Documentation
├── examples/                     # Usage examples
├── prompts/                      # LLM prompts
├── scripts/                      # Pipeline scripts
├── src/                          # Core library
└── tests/                        # Unit and integration tests
```

## Developer commands

```bash
make setup          # Install dependencies
make test           # Run tests
make test-cov       # Run tests with coverage report
make test-cov-report # Generate HTML coverage report
make lint           # Lint code
make build          # Build package
make clean          # Clean build artifacts
```

## Compatibility matrix

| Component | Supported |
| --- | --- |
| OS | macOS, Linux (Windows unverified) |
| Python | 3.11, 3.12 |

## Documentation

- `SETUP.md` for detailed setup steps.
- `docs/README.md` for pipeline and data flow notes.
- `tests/README.md` for test strategy.

## License

Apache-2.0. See `LICENSE`.

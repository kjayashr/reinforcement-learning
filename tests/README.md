# Tests

Comprehensive test suite following best practices for readability, maintainability, and reliability.

## Test Structure

All tests follow the **arrange-act-assert** pattern and are designed as living documentation.

### Unit Tests

- **`test_schemas.py`** - Tests for Pydantic schema validation
  - Source schema validation (page numbers, page ranges, citation data)
  - Principle schema validation (ID format, field lengths, required fields)
  - ChapterChunk and ExtractionResult schema validation

- **`test_models_gemini.py`** - Tests for Gemini model wrapper and response parsing
  - JSON extraction from messy LLM responses (code fences, leading/trailing text)
  - Principle item validation
  - Retry logic for different error types (rate limits, server errors, timeouts)

- **`test_chunker.py`** - Tests for chunking logic
  - Front/back matter detection and exclusion
  - Chapter chunking with overlap handling
  - Coverage validation (gaps, overlaps, suspicious sizes)
  - Fixed-size fallback chunking

- **`test_validator.py`** - Tests for principle validation
  - Basic validation without LLM
  - Confidence-based filtering
  - Batch validation

- **`test_extractor.py`** - Tests for extraction coordination
  - Initialization with default and custom models
  - Single chunk extraction
  - Full book extraction with chunking
  - Dry run mode
  - Excluded chunk handling

### Integration Tests

- **`test_pipeline_validation.py`** - End-to-end pipeline validation
  - PDF extraction quality
  - Chunking coverage
  - Response parsing
  - Retry logic

## Running Tests

```bash
# Run all tests
pytest tests/
# or
make test

# Run specific test file
pytest tests/test_schemas.py

# Run with verbose output
pytest tests/ -v

# Run with coverage (terminal output)
pytest tests/ --cov=src --cov-report=term-missing
# or
make test-cov

# Generate HTML coverage report
pytest tests/ --cov=src --cov-report=html
# or
make test-cov-report
# Then open htmlcov/index.html in your browser
```

## Test Coverage

The project uses `pytest-cov` for test coverage reporting. Coverage configuration is defined in `pyproject.toml`.

- Coverage reports exclude test files, `__pycache__`, and `__init__.py` files
- HTML reports are generated in the `htmlcov/` directory
- Coverage thresholds and exclusions can be configured in `pyproject.toml` under `[tool.coverage.*]`

## Test Philosophy

- **One test validates one behavior** - Each test focuses on a single aspect
- **Clear descriptive names** - Test names read like sentences explaining what is being tested
- **Arrange-Act-Assert structure** - Explicit setup, execution, and verification phases
- **Test behavior, not implementation** - Tests verify outcomes users care about
- **Edge cases and failure paths** - Both happy paths and error conditions are covered
- **No shared mutable state** - Each test is independent and deterministic

# Logging Guide

The project uses a centralized logging configuration that provides clean, structured logging with Rich console output.

## Quick Start

```python
from src.logger import get_logger

logger = get_logger(__name__)

logger.debug("Detailed debugging information")
logger.info("General information")
logger.warning("Warning message")
logger.error("Error occurred")
logger.critical("Critical error")
```

## Configuration

### Automatic Initialization

Logging is automatically initialized when you import `get_logger` or any module that uses it. Default settings:
- **Level**: INFO
- **Output**: Console only (stderr)
- **Format**: Rich-formatted (if Rich is available), otherwise standard format

### Environment Variables

You can configure logging via environment variables:

```bash
# Set log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
export LOG_LEVEL=DEBUG

# Set log file path
export LOG_FILE=logs/app.log

# Disable auto-initialization (if you want manual control)
export AUTO_INIT_LOGGING=false
```

### Manual Configuration

For more control, you can manually configure logging:

```python
from src.logger import setup_logging
from pathlib import Path

# Configure with custom settings
setup_logging(
    level="DEBUG",
    log_file=Path("logs/app.log"),
    use_rich=True
)
```

## Features

### Rich Console Output

When Rich is available (it's a project dependency), logging uses Rich's beautiful console output:
- Color-coded log levels
- Formatted timestamps
- Rich tracebacks for exceptions
- Path information in debug mode

### File Logging

When a log file is specified, detailed logs are written with timestamps:
```
2024-01-15 10:30:45,123 - src.models.gemini - INFO - Successfully extracted 5 principles
```

### Logger Names

Loggers are automatically named based on the module path:
- `src.models.gemini` - Gemini model wrapper
- `src.extractor` - Principle extractor
- `src.pdf_processor` - PDF processing

This makes it easy to filter logs by component.

## Best Practices

1. **Use module-level loggers**: Always use `get_logger(__name__)` at the module level
2. **Appropriate log levels**:
   - `DEBUG`: Detailed diagnostic information
   - `INFO`: General informational messages
   - `WARNING`: Warning messages (e.g., validation failures)
   - `ERROR`: Error conditions that don't stop execution
   - `CRITICAL`: Critical errors that may stop execution
3. **Structured messages**: Include context in log messages
   ```python
   logger.info(f"Successfully extracted {len(principles)} principles from chapter {chapter_num}")
   ```
4. **Exception logging**: Use `logger.exception()` in exception handlers to automatically include traceback

## Examples

### Basic Usage

```python
from src.logger import get_logger

logger = get_logger(__name__)

def process_data(data):
    logger.info(f"Processing {len(data)} items")
    try:
        result = do_work(data)
        logger.info(f"Successfully processed {len(result)} items")
        return result
    except Exception as e:
        logger.error(f"Failed to process data: {e}")
        logger.exception("Full traceback:")
        raise
```

### Custom Configuration

```python
from src.logger import setup_logging, get_logger
from pathlib import Path

# Set up logging before importing other modules
setup_logging(
    level="DEBUG",
    log_file=Path("logs/debug.log"),
    use_rich=True
)

# Now use loggers normally
logger = get_logger(__name__)
logger.debug("This will appear in both console and log file")
```

## Integration with Scripts

Scripts can initialize logging at startup:

```python
#!/usr/bin/env python3
"""Example script with logging."""

from pathlib import Path
from src.logger import setup_logging, get_logger

# Initialize logging for this script
setup_logging(
    level="INFO",
    log_file=Path("logs/script.log")
)

logger = get_logger(__name__)

def main():
    logger.info("Starting script")
    # ... script logic ...
    logger.info("Script completed")

if __name__ == "__main__":
    main()
```


"""Centralized logging configuration for the persuasion extraction pipeline."""

import logging
import sys
from pathlib import Path
from typing import Optional

# Rich is already a dependency, use it for beautiful console output
try:
    from rich.logging import RichHandler
    from rich.console import Console
    from rich.traceback import install as install_rich_traceback
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


def setup_logging(
    level: str = "INFO",
    log_file: Optional[Path] = None,
    format_string: Optional[str] = None,
    use_rich: bool = True,
) -> logging.Logger:
    """
    Configure logging for the application.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional path to log file. If None, only console logging.
        format_string: Optional custom format string. If None, uses default.
        use_rich: Whether to use Rich for console output (if available)
    
    Returns:
        Root logger instance
    """
    # Convert string level to logging constant
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Clear any existing handlers
    root_logger.handlers.clear()
    
    # Default format strings
    if format_string is None:
        detailed_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        simple_format = "%(levelname)s - %(name)s - %(message)s"
    else:
        detailed_format = format_string
        simple_format = format_string
    
    # Console handler
    if use_rich and RICH_AVAILABLE:
        # Use Rich for beautiful console output
        console = Console(stderr=True)
        console_handler = RichHandler(
            console=console,
            show_time=True,
            show_path=True,
            rich_tracebacks=True,
            tracebacks_show_locals=False,
        )
        console_handler.setLevel(log_level)
        root_logger.addHandler(console_handler)
        
        # Install rich traceback globally for better error messages
        install_rich_traceback(show_locals=False)
    else:
        # Fallback to standard StreamHandler
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(logging.Formatter(simple_format))
        root_logger.addHandler(console_handler)
    
    # File handler (if specified)
    if log_file:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(log_level)
        file_handler.setFormatter(logging.Formatter(detailed_format))
        root_logger.addHandler(file_handler)
    
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a module.
    
    This is a convenience function that follows the pattern:
    logger = get_logger(__name__)
    
    Args:
        name: Logger name (typically __name__)
    
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


# Initialize logging on import (can be overridden by calling setup_logging)
# Default to INFO level, console only
_setup_called = False


def initialize_logging(level: Optional[str] = None):
    """
    Initialize logging with default settings.
    
    Can be called explicitly, or will be called automatically on first logger use.
    
    Args:
        level: Optional log level. If None, uses INFO or environment variable LOG_LEVEL
    """
    global _setup_called
    if _setup_called:
        return
    
    import os
    log_level = level or os.getenv("LOG_LEVEL", "INFO")
    
    # Check if log file is specified in environment
    log_file = os.getenv("LOG_FILE")
    log_path = Path(log_file) if log_file else None
    
    setup_logging(level=log_level, log_file=log_path)
    _setup_called = True


# Auto-initialize on import (can be disabled by setting environment variable)
import os
if os.getenv("AUTO_INIT_LOGGING", "true").lower() == "true":
    initialize_logging()


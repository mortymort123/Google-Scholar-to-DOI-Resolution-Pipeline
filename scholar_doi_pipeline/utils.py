"""
Core utility functions for the Scholar DOI Pipeline

Provides text normalization, retry logic, and logging configuration.
"""

import logging
import time
import random
import unicodedata
import re
from functools import wraps
from typing import Callable, Any


def normalize_title(title: str) -> str:
    """
    Normalize a paper title for fuzzy matching.

    Applies Unicode normalization, removes accents, converts to lowercase,
    removes punctuation, and normalizes whitespace.

    Args:
        title: The paper title to normalize

    Returns:
        Normalized title string suitable for fuzzy matching

    Example:
        >>> normalize_title("Attention Is All You Need!")
        "attention is all you need"
    """
    # Apply Unicode NFKD normalization
    normalized = unicodedata.normalize('NFKD', title)

    # Remove accents by filtering out combining characters
    without_accents = ''.join([c for c in normalized if not unicodedata.combining(c)])

    # Convert to lowercase
    lower = without_accents.lower()

    # Remove punctuation (keep only alphanumeric and spaces)
    # This regex keeps letters, numbers, and spaces
    no_punct = re.sub(r'[^a-z0-9\s]', '', lower)

    # Strip leading/trailing whitespace and collapse multiple spaces
    cleaned = ' '.join(no_punct.split())

    return cleaned


def retry(max_attempts: int = 3, backoff: float = 2.0, exceptions: tuple = (Exception,)):
    """
    Decorator to retry a function on failure with exponential backoff.

    Args:
        max_attempts: Maximum number of attempts (default: 3)
        backoff: Base backoff multiplier in seconds (default: 2.0)
        exceptions: Tuple of exception types to catch (default: (Exception,))

    Returns:
        Decorated function with retry logic

    Example:
        @retry(max_attempts=3, backoff=1.0, exceptions=(requests.RequestException,))
        def fetch_data():
            return requests.get("https://api.example.com/data")
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            logger = logging.getLogger("scholar_doi_pipeline")

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_attempts - 1:
                        # Final attempt - re-raise the exception
                        logger.error(
                            f"{func.__name__} failed after {max_attempts} attempts: {str(e)}"
                        )
                        raise

                    # Calculate wait time with exponential backoff and jitter
                    wait_time = backoff * (2 ** attempt) + random.uniform(0, 1)

                    logger.warning(
                        f"{func.__name__} attempt {attempt + 1}/{max_attempts} failed: {str(e)}. "
                        f"Retrying in {wait_time:.2f}s..."
                    )

                    time.sleep(wait_time)

        return wrapper
    return decorator


def setup_logging(level: str = "INFO") -> logging.Logger:
    """
    Set up logging configuration for the package.

    Creates a logger with console output and formatted messages.

    Args:
        level: Log level as string (DEBUG, INFO, WARNING, ERROR, CRITICAL)

    Returns:
        Configured logger instance

    Example:
        >>> logger = setup_logging("DEBUG")
        >>> logger.info("Starting pipeline")
    """
    # Create logger for the package
    logger = logging.getLogger("scholar_doi_pipeline")

    # Set log level
    log_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(log_level)

    # Avoid adding multiple handlers if function is called multiple times
    if not logger.handlers:
        # Create console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)

        # Create formatter
        formatter = logging.Formatter(
            fmt='[%(asctime)s] %(levelname)s - %(name)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # Add formatter to handler
        console_handler.setFormatter(formatter)

        # Add handler to logger
        logger.addHandler(console_handler)

    return logger

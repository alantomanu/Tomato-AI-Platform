"""
Logging utilities for infrastructure layer.
"""

import logging
import sys
from typing import Any


def configure_logging(
    level: str = "INFO",
    format: str = "json",
    include_timestamp: bool = True,
) -> None:
    """
    Configure logging for infrastructure layer.

    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        format: Log format (json, text)
        include_timestamp: Include timestamp in logs
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    # Configure format based on preference
    if format == "json":
        # In production, use structured JSON logging
        # For now, use a simple format
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    else:
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    logging.basicConfig(
        level=log_level,
        format=log_format,
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    # Reduce noise from third-party libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("google").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)


class StructuredLogger:
    """
    Structured logger with context support.

    Placeholder for future structured logging implementation.
    In production, integrate with:
    - python-json-logger
    - structlog
    - ELK stack
    - CloudWatch Logs
    """

    def __init__(self, name: str, context: dict[str, Any] | None = None) -> None:
        """
        Initialize structured logger.

        Args:
            name: Logger name
            context: Default context to include in all logs
        """
        self.logger = logging.getLogger(name)
        self.context = context or {}

    def log(self, level: str, message: str, **kwargs: Any) -> None:
        """
        Log a message with context.

        Args:
            level: Log level
            message: Log message
            **kwargs: Additional context
        """
        log_data = {**self.context, **kwargs}
        extra_info = " | ".join(f"{k}={v}" for k, v in log_data.items())
        log_method = getattr(self.logger, level.lower())
        log_method(f"{message} | {extra_info}")

    def info(self, message: str, **kwargs: Any) -> None:
        """Log info message."""
        self.log("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs: Any) -> None:
        """Log warning message."""
        self.log("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs: Any) -> None:
        """Log error message."""
        self.log("ERROR", message, **kwargs)

    def debug(self, message: str, **kwargs: Any) -> None:
        """Log debug message."""
        self.log("DEBUG", message, **kwargs)

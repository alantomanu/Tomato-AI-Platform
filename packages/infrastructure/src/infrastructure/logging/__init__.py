"""
Logging configuration for infrastructure layer.

Provides structured logging for adapters and providers.
"""

from infrastructure.logging.logger import configure_logging, get_logger

__all__ = ["get_logger", "configure_logging"]

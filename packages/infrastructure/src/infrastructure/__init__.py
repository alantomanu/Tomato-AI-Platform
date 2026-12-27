"""
Infrastructure layer: gateway implementations and system adapters.
"""

__version__ = "0.1.0"

from infrastructure.adapters.eventing import EventPublisherAdapter, SQLAlchemyOutboxRepository
from infrastructure.adapters.file_storage import FileStorageAdapter

__all__ = [
    "EventPublisherAdapter",
    "SQLAlchemyOutboxRepository",
    "FileStorageAdapter",
]

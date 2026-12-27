"""Base domain event structure."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class DomainEvent:
    """Base class for all domain events.

    Domain events represent something that happened in the business domain.
    They are immutable and named in past tense.
    """

    event_id: str
    event_type: str
    timestamp: datetime
    aggregate_id: str
    payload: dict[str, Any]

    @staticmethod
    def generate_event_id() -> str:
        """Generate a unique event ID."""
        return str(uuid4())

    @staticmethod
    def now() -> datetime:
        """Get current timestamp."""
        return datetime.now()

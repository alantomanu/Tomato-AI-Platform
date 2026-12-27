"""Event types and models for the eventing package."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class EventMetadata:
    """
    Event metadata for tracing and observability.

    - correlation_id: Groups all events belonging to the same workflow/request
    - causation_id: Identifies the direct parent event that caused this event
    - timestamp: When the event occurred
    - user_id: Optional user who triggered the event
    - source: Optional source system/service that published the event
    - traceparent / tracestate: Optional W3C Trace Context for distributed tracing
    """

    correlation_id: str
    timestamp: datetime
    causation_id: str | None = None
    user_id: str | None = None
    source: str | None = None
    traceparent: str | None = None
    tracestate: str | None = None


@dataclass(frozen=True)
class EventEnvelope:
    """
    Event envelope wrapping domain events with metadata.
    Provider-agnostic wrapper for event transport.
    """

    event_id: str
    event_type: str
    aggregate_id: str
    payload: dict[str, Any]
    metadata: EventMetadata


@dataclass(frozen=True)
class PublishResult:
    """Result of publishing an event."""

    event_id: str
    published: bool
    timestamp: datetime
    error: str | None = None


@dataclass(frozen=True)
class ConsumptionContext:
    """Context provided when consuming/handling events."""

    event_id: str
    event_type: str
    correlation_id: str
    timestamp: datetime
    retry_count: int
    max_retries: int
    causation_id: str | None = None


@dataclass(frozen=True)
class PublishConfig:
    """Configuration for event publishing behavior."""

    ensure_delivery: bool = True
    timeout: int | None = None
    retries: int = 3


@dataclass(frozen=True)
class SubscriptionConfig:
    """Configuration for event subscription behavior."""

    max_retries: int = 3
    retry_delay: int = 1000  # milliseconds
    dead_letter_queue: str | None = None
    concurrency: int = 1


__all__ = [
    "EventMetadata",
    "EventEnvelope",
    "PublishResult",
    "ConsumptionContext",
    "PublishConfig",
    "SubscriptionConfig",
]

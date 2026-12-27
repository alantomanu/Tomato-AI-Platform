"""Event models and utilities."""

from typing import Any

from eventing.types import EventEnvelope, EventMetadata


def domain_event_to_envelope(domain_event: Any) -> EventEnvelope:
    """
    Convert a domain event to an event envelope.

    Args:
        domain_event: Domain event with event_id, event_type, timestamp, aggregate_id, payload

    Returns:
        EventEnvelope suitable for publishing
    """
    metadata = EventMetadata(
        correlation_id=domain_event.payload.get("correlation_id", domain_event.event_id),
        causation_id=domain_event.payload.get("causation_id"),
        timestamp=domain_event.timestamp,
        user_id=domain_event.payload.get("user_id"),
        source=domain_event.payload.get("source", "backend-api"),
    )

    return EventEnvelope(
        event_id=domain_event.event_id,
        event_type=domain_event.event_type,
        aggregate_id=domain_event.aggregate_id,
        payload=domain_event.payload,
        metadata=metadata,
    )


__all__ = ["domain_event_to_envelope"]

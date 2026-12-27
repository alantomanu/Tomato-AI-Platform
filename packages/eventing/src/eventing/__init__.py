"""Eventing package - Provider-agnostic event-driven architecture abstractions."""

from eventing.interfaces import (
    EventConsumer,
    EventHandler,
    EventPublisher,
    MessageDispatcher,
    OutboxRepository,
)
from eventing.models import domain_event_to_envelope
from eventing.types import (
    ConsumptionContext,
    EventEnvelope,
    EventMetadata,
    PublishConfig,
    PublishResult,
    SubscriptionConfig,
)

__all__ = [
    # Interfaces
    "EventPublisher",
    "EventConsumer",
    "EventHandler",
    "MessageDispatcher",
    "OutboxRepository",
    # Types
    "EventEnvelope",
    "EventMetadata",
    "PublishResult",
    "ConsumptionContext",
    "PublishConfig",
    "SubscriptionConfig",
    # Utilities
    "domain_event_to_envelope",
]

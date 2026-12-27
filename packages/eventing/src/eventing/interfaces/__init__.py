"""Eventing interfaces - Provider-agnostic abstractions."""

from collections.abc import Awaitable, Callable
from typing import Protocol

from eventing.types import (
    ConsumptionContext,
    EventEnvelope,
    PublishConfig,
    PublishResult,
    SubscriptionConfig,
)


class EventPublisher(Protocol):
    """
    EventPublisher - Abstraction for publishing domain events.

    Implementations must not expose broker-specific parameters.
    This interface is provider-agnostic and can be implemented
    by Redis, Kafka, RabbitMQ, SQS, or any messaging system.
    """

    async def publish(
        self, event: EventEnvelope, config: PublishConfig | None = None
    ) -> PublishResult:
        """
        Publish a single event.

        Args:
            event: Event envelope to publish
            config: Optional publish configuration

        Returns:
            PublishResult with status and metadata
        """
        ...

    async def publish_batch(
        self, events: list[EventEnvelope], config: PublishConfig | None = None
    ) -> list[PublishResult]:
        """
        Publish multiple events atomically (if supported by provider).

        Args:
            events: List of event envelopes to publish
            config: Optional publish configuration

        Returns:
            List of PublishResult for each event
        """
        ...


EventHandler = Callable[[EventEnvelope, ConsumptionContext], Awaitable[None]]
"""
EventHandler - Function signature for handling consumed events.

Handlers receive the event and a consumption context with metadata
for retry logic, correlation tracking, etc.
"""


class EventConsumer(Protocol):
    """
    EventConsumer - Abstraction for consuming events from a message broker.

    This interface allows subscribing to specific event types and
    registering handlers without knowing the underlying transport.
    """

    async def subscribe(
        self,
        event_type: str,
        handler: EventHandler,
        config: SubscriptionConfig | None = None,
    ) -> str:
        """
        Subscribe to events of a specific type.

        Args:
            event_type: Type of events to subscribe to
            handler: Handler function to process events
            config: Optional subscription configuration

        Returns:
            Subscription ID for management
        """
        ...

    async def unsubscribe(self, subscription_id: str) -> None:
        """
        Unsubscribe from events.

        Args:
            subscription_id: ID returned from subscribe()
        """
        ...

    async def start(self) -> None:
        """Start consuming events (begin processing)."""
        ...

    async def stop(self) -> None:
        """Stop consuming events (graceful shutdown)."""
        ...


class MessageDispatcher(Protocol):
    """
    MessageDispatcher - Orchestrates dispatching events to registered handlers.

    This abstraction sits between the consumer and handlers, providing
    routing, error handling, and retry logic.
    """

    def register(self, event_type: str, handler: EventHandler) -> None:
        """
        Register a handler for a specific event type.

        Args:
            event_type: Type of events this handler processes
            handler: Handler function
        """
        ...

    async def dispatch(self, event: EventEnvelope, context: ConsumptionContext) -> None:
        """
        Dispatch an event to its registered handler.

        Args:
            event: Event envelope to dispatch
            context: Consumption context with retry information
        """
        ...

    def get_registered_event_types(self) -> list[str]:
        """
        Get all registered event types.

        Returns:
            List of event type strings
        """
        ...


class OutboxRepository(Protocol):
    """
    OutboxRepository - Implements the Outbox Pattern for reliable event delivery.

    Events are saved to an outbox table in the same transaction as business data.
    A background process publishes events from the outbox and marks them as published.
    """

    async def save(self, event: EventEnvelope) -> None:
        """
        Save an event to the outbox.

        Args:
            event: Event envelope to save
        """
        ...

    async def get_unpublished(self, limit: int = 100) -> list[EventEnvelope]:
        """
        Get unpublished events for processing.

        Args:
            limit: Maximum number of events to retrieve

        Returns:
            List of unpublished event envelopes
        """
        ...

    async def mark_as_published(self, event_ids: list[str]) -> None:
        """
        Mark events as published after successful delivery.

        Args:
            event_ids: List of event IDs to mark as published
        """
        ...

    async def mark_as_failed(self, event_ids: list[str], error: str) -> None:
        """
        Mark events as failed after max retries exceeded.

        Args:
            event_ids: List of event IDs to mark as failed
            error: Error message describing the failure
        """
        ...


__all__ = [
    "EventPublisher",
    "EventConsumer",
    "EventHandler",
    "MessageDispatcher",
    "OutboxRepository",
]

"""
Metrics collection for event-driven architecture observability.

Provides metrics tracking for outbox dispatching, event publishing,
event consumption, and reliability characteristics.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class OutboxMetrics:
    """Metrics for outbox dispatcher."""

    total_fetched: int = 0
    total_dispatched: int = 0
    total_retried: int = 0
    total_dead_lettered: int = 0
    total_failed: int = 0
    total_cycles: int = 0
    total_duration_ms: float = 0.0
    last_cycle_at: datetime | None = None


@dataclass
class PublisherMetrics:
    """Metrics for event publisher."""

    total_published: int = 0
    total_failed: int = 0
    total_circuit_breaker_rejections: int = 0
    circuit_breaker_state: str = "closed"
    last_publish_at: datetime | None = None


@dataclass
class ConsumerMetrics:
    """Metrics for event consumer."""

    total_consumed: int = 0
    total_processed: int = 0
    total_failed: int = 0
    total_duplicates: int = 0
    total_poison_messages: int = 0
    last_consume_at: datetime | None = None
    by_event_type: dict[str, int] = field(default_factory=dict)


class MetricsCollector:
    """
    Collects and aggregates metrics for event-driven components.

    Provides a centralized location for tracking operational metrics
    that can be exported to monitoring systems (Prometheus, CloudWatch, etc.).
    """

    def __init__(self) -> None:
        """Initialize metrics collector."""
        self.outbox = OutboxMetrics()
        self.publisher = PublisherMetrics()
        self.consumer = ConsumerMetrics()

    def record_outbox_cycle(
        self,
        fetched: int,
        dispatched: int,
        retried: int,
        dead_lettered: int,
        failed: int,
        duration_ms: float,
    ) -> None:
        """
        Record outbox dispatcher cycle metrics.

        Args:
            fetched: Events fetched from outbox
            dispatched: Events successfully dispatched
            retried: Events marked for retry
            dead_lettered: Events dead-lettered
            failed: Events that failed unexpectedly
            duration_ms: Cycle duration in milliseconds
        """
        self.outbox.total_fetched += fetched
        self.outbox.total_dispatched += dispatched
        self.outbox.total_retried += retried
        self.outbox.total_dead_lettered += dead_lettered
        self.outbox.total_failed += failed
        self.outbox.total_cycles += 1
        self.outbox.total_duration_ms += duration_ms
        self.outbox.last_cycle_at = datetime.utcnow()

        logger.debug(
            "Outbox cycle metrics recorded",
            extra={
                "fetched": fetched,
                "dispatched": dispatched,
                "retried": retried,
                "dead_lettered": dead_lettered,
                "failed": failed,
                "duration_ms": duration_ms,
            },
        )

    def record_publish_success(self) -> None:
        """Record successful event publish."""
        self.publisher.total_published += 1
        self.publisher.last_publish_at = datetime.utcnow()

    def record_publish_failure(self) -> None:
        """Record failed event publish."""
        self.publisher.total_failed += 1

    def record_circuit_breaker_rejection(self) -> None:
        """Record circuit breaker rejection."""
        self.publisher.total_circuit_breaker_rejections += 1

    def update_circuit_breaker_state(self, state: str) -> None:
        """Update circuit breaker state."""
        self.publisher.circuit_breaker_state = state

    def record_consume_success(self, event_type: str) -> None:
        """Record successful event consumption."""
        self.consumer.total_consumed += 1
        self.consumer.total_processed += 1
        self.consumer.last_consume_at = datetime.utcnow()

        # Track by event type
        self.consumer.by_event_type[event_type] = (
            self.consumer.by_event_type.get(event_type, 0) + 1
        )

    def record_consume_failure(self) -> None:
        """Record failed event consumption."""
        self.consumer.total_failed += 1

    def record_duplicate_delivery(self) -> None:
        """Record duplicate event delivery."""
        self.consumer.total_duplicates += 1

    def record_poison_message(self) -> None:
        """Record poison message."""
        self.consumer.total_poison_messages += 1

    def get_all_metrics(self) -> dict[str, Any]:
        """
        Get all collected metrics.

        Returns:
            Dictionary with all metrics
        """
        return {
            "outbox": {
                "total_fetched": self.outbox.total_fetched,
                "total_dispatched": self.outbox.total_dispatched,
                "total_retried": self.outbox.total_retried,
                "total_dead_lettered": self.outbox.total_dead_lettered,
                "total_failed": self.outbox.total_failed,
                "total_cycles": self.outbox.total_cycles,
                "average_cycle_duration_ms": (
                    self.outbox.total_duration_ms / self.outbox.total_cycles
                    if self.outbox.total_cycles > 0
                    else 0
                ),
                "last_cycle_at": (
                    self.outbox.last_cycle_at.isoformat()
                    if self.outbox.last_cycle_at
                    else None
                ),
                "dispatch_success_rate": (
                    self.outbox.total_dispatched / self.outbox.total_fetched
                    if self.outbox.total_fetched > 0
                    else 0
                ),
            },
            "publisher": {
                "total_published": self.publisher.total_published,
                "total_failed": self.publisher.total_failed,
                "total_circuit_breaker_rejections": self.publisher.total_circuit_breaker_rejections,
                "circuit_breaker_state": self.publisher.circuit_breaker_state,
                "last_publish_at": (
                    self.publisher.last_publish_at.isoformat()
                    if self.publisher.last_publish_at
                    else None
                ),
                "publish_success_rate": (
                    self.publisher.total_published
                    / (self.publisher.total_published + self.publisher.total_failed)
                    if (self.publisher.total_published + self.publisher.total_failed)
                    > 0
                    else 0
                ),
            },
            "consumer": {
                "total_consumed": self.consumer.total_consumed,
                "total_processed": self.consumer.total_processed,
                "total_failed": self.consumer.total_failed,
                "total_duplicates": self.consumer.total_duplicates,
                "total_poison_messages": self.consumer.total_poison_messages,
                "last_consume_at": (
                    self.consumer.last_consume_at.isoformat()
                    if self.consumer.last_consume_at
                    else None
                ),
                "by_event_type": self.consumer.by_event_type,
                "consume_success_rate": (
                    self.consumer.total_processed / self.consumer.total_consumed
                    if self.consumer.total_consumed > 0
                    else 0
                ),
                "duplicate_rate": (
                    self.consumer.total_duplicates / self.consumer.total_consumed
                    if self.consumer.total_consumed > 0
                    else 0
                ),
            },
        }

    def reset(self) -> None:
        """Reset all metrics."""
        self.outbox = OutboxMetrics()
        self.publisher = PublisherMetrics()
        self.consumer = ConsumerMetrics()
        logger.info("Metrics reset")

"""
Outbox Dispatcher for reliable event publishing.

Implements the Outbox Pattern dispatcher that:
1. Polls outbox table for pending events
2. Publishes them via eventing gateway abstraction
3. Marks them as dispatched on success
4. Implements retry strategy with exponential backoff
5. Handles dead-lettering for permanently failed events
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from eventing import EventEnvelope
from observability.trace_propagation import envelope_trace_context
from sqlalchemy.exc import ProgrammingError

logger = logging.getLogger(__name__)


def _event_outbox_table_missing(exc: BaseException) -> bool:
    """True when PostgreSQL reports the outbox relation is missing (migrations not applied)."""
    parts = [str(exc).lower()]
    orig = getattr(exc, "orig", None)
    if orig is not None:
        parts.append(str(orig).lower())
    blob = " ".join(parts)
    return "event_outbox" in blob and "does not exist" in blob


@dataclass(frozen=True)
class RetryPolicy:
    """
    Retry policy configuration for outbox dispatcher.

    Implements exponential backoff with configurable limits.
    """

    max_retries: int = 5
    initial_delay_seconds: float = 1.0
    max_delay_seconds: float = 300.0
    backoff_multiplier: float = 2.0

    def calculate_delay(self, retry_count: int) -> float:
        """
        Calculate retry delay using exponential backoff.

        Args:
            retry_count: Current retry attempt number

        Returns:
            Delay in seconds before next retry
        """
        delay = self.initial_delay_seconds * (self.backoff_multiplier**retry_count)
        return min(delay, self.max_delay_seconds)


@dataclass
class DispatchMetrics:
    """Metrics for a single dispatch cycle."""

    fetched: int = 0
    dispatched: int = 0
    retried: int = 0
    dead_lettered: int = 0
    failed: int = 0
    duration_ms: float = 0.0
    outbox_table_missing: bool = False


class OutboxDispatcher:
    """
    Outbox Dispatcher implementing reliable event publishing pattern.

    Responsibilities:
    - Poll outbox for pending events (oldest first)
    - Publish events via eventing abstraction (gateway pattern)
    - Mark events as dispatched on success
    - Implement retry strategy with exponential backoff
    - Dead-letter events exceeding max retries
    - Batch processing with configurable limits
    - Structured logging for observability

    Architecture Rules:
    - Uses eventing gateway abstraction only (no direct broker access)
    - Must not contain business logic
    - Safe to run concurrently with restart recovery
    - Idempotent dispatch operations
    """

    def __init__(
        self,
        outbox_repository: Any,
        event_publisher: Any,
        retry_policy: RetryPolicy | None = None,
        batch_size: int = 100,
        poll_interval: float = 1.0,
        session_factory: Any = None,
    ) -> None:
        """
        Initialize outbox dispatcher.

        Args:
            outbox_repository: Outbox repository adapter, or None if using session_factory
            event_publisher: Event publisher (gateway abstraction)
            retry_policy: Retry configuration (defaults to standard policy)
            batch_size: Maximum events per dispatch cycle
            poll_interval: Seconds between polling when no events found
            session_factory: Factory for creating database sessions per cycle
        """
        self.outbox_repository = outbox_repository
        self.event_publisher = event_publisher
        self.retry_policy = retry_policy or RetryPolicy()
        self.batch_size = batch_size
        self.poll_interval = poll_interval
        self._session_factory = session_factory
        self._running = False
        self._logged_outbox_table_hint = False

    async def start(self) -> None:
        """Start the dispatcher loop."""
        self._running = True
        logger.info(
            "Outbox dispatcher started",
            extra={
                "batch_size": self.batch_size,
                "poll_interval": self.poll_interval,
                "max_retries": self.retry_policy.max_retries,
            },
        )

        while self._running:
            try:
                metrics = await self.dispatch_batch()

                if metrics.outbox_table_missing:
                    await asyncio.sleep(max(self.poll_interval, 30.0))
                elif metrics.fetched == 0:
                    await asyncio.sleep(self.poll_interval)
                else:
                    logger.info(
                        "Dispatch cycle completed",
                        extra={
                            "fetched": metrics.fetched,
                            "dispatched": metrics.dispatched,
                            "retried": metrics.retried,
                            "dead_lettered": metrics.dead_lettered,
                            "failed": metrics.failed,
                            "duration_ms": metrics.duration_ms,
                        },
                    )

            except Exception as e:
                logger.error(
                    "Error in outbox dispatcher loop",
                    exc_info=True,
                    extra={"error": str(e)},
                )
                await asyncio.sleep(self.poll_interval)

    async def stop(self) -> None:
        """Stop the dispatcher gracefully."""
        self._running = False
        logger.info("Outbox dispatcher stopped")

    async def dispatch_batch(self) -> DispatchMetrics:
        """
        Dispatch one batch of pending outbox events.

        Creates a new database session per batch to ensure proper
        transaction boundaries and avoid session reuse issues.

        Fetches events with status='pending' that are ready for dispatch
        (either never attempted or past their retry delay).

        Returns:
            DispatchMetrics with cycle statistics
        """
        start_time = datetime.utcnow()
        metrics = DispatchMetrics()

        if self._session_factory is None:
            logger.error("Session factory not configured for outbox dispatcher")
            return metrics

        async with self._session_factory() as session:
            try:
                from infrastructure.adapters.eventing.outbox_repository_adapter import (
                    SQLAlchemyOutboxRepository,
                )

                repo = SQLAlchemyOutboxRepository(session)

                events = await repo.get_unpublished(self.batch_size)
                metrics.fetched = len(events)

                if not events:
                    return metrics

                logger.debug(f"Fetched {len(events)} pending events from outbox")

                for event in events:
                    try:
                        await self._dispatch_single_event(event, metrics, repo)
                        await session.commit()
                    except Exception as e:
                        await session.rollback()
                        metrics.failed += 1
                        logger.error(
                            "Unexpected error dispatching event",
                            exc_info=True,
                            extra={
                                "event_id": event.event_id,
                                "event_type": event.event_type,
                                "error": str(e),
                            },
                        )

            except ProgrammingError as e:
                await session.rollback()
                if _event_outbox_table_missing(e):
                    metrics.outbox_table_missing = True
                    if not self._logged_outbox_table_hint:
                        self._logged_outbox_table_hint = True
                        logger.warning(
                            "Outbox table `event_outbox` is missing. Apply database migrations "
                            "from apps/api (e.g. `cd apps/api && uv run alembic upgrade head`), "
                            "then restart the worker. Retrying on a longer interval."
                        )
                else:
                    logger.error(
                        "Error fetching events from outbox",
                        exc_info=True,
                        extra={"error": str(e)},
                    )
            except Exception as e:
                await session.rollback()
                logger.error(
                    "Error fetching events from outbox",
                    exc_info=True,
                    extra={"error": str(e)},
                )

        end_time = datetime.utcnow()
        metrics.duration_ms = (end_time - start_time).total_seconds() * 1000

        return metrics

    async def _dispatch_single_event(
        self, event: EventEnvelope, metrics: DispatchMetrics, repo: Any
    ) -> None:
        """
        Dispatch a single event with retry handling.

        Args:
            event: Event envelope to dispatch
            metrics: Metrics object to update
            repo: Outbox repository for this transaction
        """
        try:
            with envelope_trace_context(event, span_name="outbox.dispatch.publish"):
                result = await self.event_publisher.publish(event)

            if result.published:
                await repo.mark_as_published([event.event_id])
                metrics.dispatched += 1
                logger.info(
                    "Event dispatched successfully",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "correlation_id": event.metadata.correlation_id,
                    },
                )
            else:
                await self._handle_dispatch_failure(
                    event, result.error or "Unknown error", metrics, repo
                )

        except Exception as e:
            await self._handle_dispatch_failure(event, str(e), metrics, repo)

    async def _handle_dispatch_failure(
        self, event: EventEnvelope, error: str, metrics: DispatchMetrics, repo: Any
    ) -> None:
        """
        Handle failed dispatch attempt with retry logic.

        Args:
            event: Event that failed to dispatch
            error: Error message
            metrics: Metrics to update
            repo: Outbox repository for this transaction
        """
        retry_count = await self._get_retry_count(event.event_id, repo)

        if retry_count >= self.retry_policy.max_retries:
            await repo.mark_as_dead_lettered(
                event.event_id,
                f"Exceeded max retries ({self.retry_policy.max_retries}): {error}",
            )
            metrics.dead_lettered += 1
            logger.warning(
                "Event dead-lettered after max retries",
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "correlation_id": event.metadata.correlation_id,
                    "retry_count": retry_count,
                    "max_retries": self.retry_policy.max_retries,
                    "last_error": error,
                },
            )
        else:
            retry_delay = self.retry_policy.calculate_delay(retry_count)
            await repo.mark_for_retry(event.event_id, error, retry_delay)
            metrics.retried += 1
            logger.warning(
                "Event marked for retry",
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "correlation_id": event.metadata.correlation_id,
                    "retry_count": retry_count + 1,
                    "retry_delay_seconds": retry_delay,
                    "error": error,
                },
            )

    async def _get_retry_count(self, event_id: str, repo: Any) -> int:
        """
        Get current retry count for an event.

        Args:
            event_id: Event ID
            repo: Outbox repository for this transaction

        Returns:
            Current retry count (0 if not found)
        """
        try:
            from infrastructure.adapters.database.models import EventOutboxModel
            from sqlalchemy import select

            stmt = select(EventOutboxModel.retry_count).where(
                EventOutboxModel.event_id == event_id
            )
            result = await repo.session.execute(stmt)
            retry_count = result.scalar_one_or_none()
            return retry_count if retry_count is not None else 0
        except Exception as e:
            logger.error(
                f"Error fetching retry count for event {event_id}: {e}",
                exc_info=True,
            )
            return 0

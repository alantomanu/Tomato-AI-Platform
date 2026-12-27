"""
Outbox Repository adapter for transactional event publishing.

Implements the OutboxRepository gateway interface from eventing package.
"""

from datetime import datetime, timedelta
from typing import Any

from eventing import EventEnvelope, EventMetadata, domain_event_to_envelope
from observability.trace_propagation import merge_active_otel_trace_into_event_envelope
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.outbox_models import EventOutboxModel


class OutboxStatus:
    """Status constants for outbox records."""

    PENDING = "pending"
    DISPATCHED = "dispatched"
    FAILED = "failed"
    DEAD_LETTERED = "dead_lettered"


class SQLAlchemyOutboxRepository:
    """
    SQLAlchemy-based outbox repository for reliable event publishing.

    Implements the Outbox Pattern:
    1. Save event to outbox table in same transaction as business data
    2. Background process publishes events from outbox
    3. Mark as published when confirmed
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Initialize outbox repository.

        Args:
            session: SQLAlchemy async session
        """
        self.session = session

    async def save(self, event: Any) -> None:
        """
        Save event to outbox table.

        Args:
            event: Domain event or event envelope to save

        Raises:
            Exception: If save fails
        """
        # Convert domain event to envelope if needed
        if not isinstance(event, EventEnvelope):
            envelope = domain_event_to_envelope(event)
        else:
            envelope = event

        envelope = merge_active_otel_trace_into_event_envelope(envelope)

        outbox_model = EventOutboxModel(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            aggregate_type=envelope.payload.get("aggregate_type"),
            aggregate_id=envelope.aggregate_id,
            payload=envelope.payload,
            event_metadata={
                "correlation_id": envelope.metadata.correlation_id,
                "causation_id": envelope.metadata.causation_id,
                "timestamp": envelope.metadata.timestamp.isoformat(),
                "user_id": envelope.metadata.user_id,
                "source": envelope.metadata.source,
                "traceparent": envelope.metadata.traceparent,
                "tracestate": envelope.metadata.tracestate,
            },
            correlation_id=envelope.metadata.correlation_id,
            causation_id=envelope.metadata.causation_id,
            status=OutboxStatus.PENDING,
            retry_count=0,
            next_retry_at=None,
            created_at=datetime.utcnow(),
            dispatched_at=None,
            failed_at=None,
            last_error=None,
            published=False,
            failed=False,
        )

        self.session.add(outbox_model)
        await self.session.flush()

    async def get_unpublished(self, limit: int = 100, lock: bool = True) -> list[EventEnvelope]:
        """
        Get unpublished events from outbox that are ready for dispatch.

        Fetches events with status='pending' where:
        - next_retry_at is NULL (never attempted), OR
        - next_retry_at is in the past (ready for retry)

        Events are ordered by created_at (oldest first) for FIFO processing.

        When lock=True, uses SELECT FOR UPDATE SKIP LOCKED for concurrent
        dispatcher safety. This ensures multiple dispatcher workers can run
        in parallel without processing the same events.

        Args:
            limit: Maximum number of events to retrieve
            lock: Whether to use row-level locking (default: True)

        Returns:
            List of unpublished event envelopes ready for dispatch
        """
        now = datetime.utcnow()

        stmt = (
            select(EventOutboxModel)
            .where(EventOutboxModel.status == OutboxStatus.PENDING)
            .where(
                or_(
                    EventOutboxModel.next_retry_at.is_(None),
                    EventOutboxModel.next_retry_at <= now,
                )
            )
            .order_by(EventOutboxModel.created_at.asc())
            .limit(limit)
        )

        # Add row-level locking for concurrent dispatcher safety
        if lock:
            stmt = stmt.with_for_update(skip_locked=True)

        result = await self.session.execute(stmt)
        models = result.scalars().all()

        return [self._to_envelope(model) for model in models]

    async def mark_as_published(self, event_ids: list[str]) -> None:
        """
        Mark events as successfully dispatched.

        Args:
            event_ids: List of event IDs to mark as published
        """
        if not event_ids:
            return

        now = datetime.utcnow()
        stmt = select(EventOutboxModel).where(EventOutboxModel.event_id.in_(event_ids))
        result = await self.session.execute(stmt)
        models = result.scalars().all()

        for model in models:
            model.status = OutboxStatus.DISPATCHED
            model.dispatched_at = now
            model.published = True
            model.published_at = now

        await self.session.flush()

    async def mark_as_failed(self, event_ids: list[str], error: str) -> None:
        """
        Mark events as permanently failed (dead-lettered).

        Args:
            event_ids: List of event IDs to mark as failed
            error: Error message describing the failure
        """
        if not event_ids:
            return

        now = datetime.utcnow()
        stmt = select(EventOutboxModel).where(EventOutboxModel.event_id.in_(event_ids))
        result = await self.session.execute(stmt)
        models = result.scalars().all()

        for model in models:
            model.status = OutboxStatus.FAILED
            model.failed = True
            model.failed_at = now
            model.last_error = error

        await self.session.flush()

    async def mark_for_retry(
        self, event_id: str, error: str, retry_delay_seconds: float
    ) -> None:
        """
        Mark event for retry after a failed dispatch attempt.

        Increments retry_count and schedules next retry attempt.

        Args:
            event_id: Event ID to mark for retry
            error: Error message from the failed attempt
            retry_delay_seconds: Seconds to wait before next retry
        """
        stmt = select(EventOutboxModel).where(EventOutboxModel.event_id == event_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if model:
            model.retry_count += 1
            model.last_error = error
            model.next_retry_at = datetime.utcnow() + timedelta(
                seconds=retry_delay_seconds
            )
            await self.session.flush()

    async def mark_as_dead_lettered(self, event_id: str, error: str) -> None:
        """
        Mark event as dead-lettered after exceeding max retries.

        Args:
            event_id: Event ID to mark as dead-lettered
            error: Final error message
        """
        now = datetime.utcnow()
        stmt = select(EventOutboxModel).where(EventOutboxModel.event_id == event_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if model:
            model.status = OutboxStatus.DEAD_LETTERED
            model.failed = True
            model.failed_at = now
            model.last_error = error
            await self.session.flush()

    async def get_backlog_stats(self) -> dict[str, Any]:
        """
        Get backlog statistics for operational monitoring.

        Returns:
            Dictionary with backlog metrics:
            - pending_count: Total pending events
            - retry_count: Events waiting for retry
            - dead_lettered_count: Dead-lettered events needing intervention
            - oldest_pending_age_seconds: Age of oldest pending event
            - backlog_by_event_type: Count by event type
        """
        now = datetime.utcnow()

        # Count by status
        status_counts = await self.session.execute(
            select(
                EventOutboxModel.status,
                func.count(EventOutboxModel.id).label("count"),
            ).group_by(EventOutboxModel.status)
        )
        status_dict = {row.status: row.count for row in status_counts}

        # Oldest pending event age
        oldest = await self.session.execute(
            select(func.min(EventOutboxModel.created_at)).where(
                EventOutboxModel.status == OutboxStatus.PENDING
            )
        )
        oldest_timestamp = oldest.scalar_one_or_none()
        oldest_age_seconds = (
            (now - oldest_timestamp).total_seconds() if oldest_timestamp else 0
        )

        # Backlog by event type
        type_counts = await self.session.execute(
            select(
                EventOutboxModel.event_type,
                func.count(EventOutboxModel.id).label("count"),
            )
            .where(EventOutboxModel.status == OutboxStatus.PENDING)
            .group_by(EventOutboxModel.event_type)
        )
        backlog_by_type = {row.event_type: row.count for row in type_counts}

        # Events waiting for retry
        retry_waiting = await self.session.execute(
            select(func.count(EventOutboxModel.id)).where(
                and_(
                    EventOutboxModel.status == OutboxStatus.PENDING,
                    EventOutboxModel.next_retry_at.isnot(None),
                    EventOutboxModel.next_retry_at > now,
                )
            )
        )

        return {
            "pending_count": status_dict.get(OutboxStatus.PENDING, 0),
            "dispatched_count": status_dict.get(OutboxStatus.DISPATCHED, 0),
            "dead_lettered_count": status_dict.get(OutboxStatus.DEAD_LETTERED, 0),
            "retry_waiting_count": retry_waiting.scalar_one(),
            "oldest_pending_age_seconds": oldest_age_seconds,
            "backlog_by_event_type": backlog_by_type,
        }

    async def get_dead_lettered_events(self, limit: int = 100) -> list[EventEnvelope]:
        """
        Get dead-lettered events that need manual intervention.

        Args:
            limit: Maximum number of events to retrieve

        Returns:
            List of dead-lettered event envelopes
        """
        stmt = (
            select(EventOutboxModel)
            .where(EventOutboxModel.status == OutboxStatus.DEAD_LETTERED)
            .order_by(EventOutboxModel.failed_at.desc())
            .limit(limit)
        )

        result = await self.session.execute(stmt)
        models = result.scalars().all()

        return [self._to_envelope(model) for model in models]

    async def reset_for_retry(self, event_id: str) -> None:
        """
        Reset a dead-lettered event for retry (manual recovery).

        Args:
            event_id: Event ID to reset
        """
        stmt = select(EventOutboxModel).where(EventOutboxModel.event_id == event_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if model:
            model.status = OutboxStatus.PENDING
            model.retry_count = 0
            model.next_retry_at = None
            model.failed = False
            model.failed_at = None
            model.last_error = None
            await self.session.flush()

    def _to_envelope(self, model: EventOutboxModel) -> EventEnvelope:
        """
        Convert outbox model to event envelope.

        Args:
            model: EventOutboxModel

        Returns:
            EventEnvelope
        """
        metadata_dict = model.event_metadata
        raw_ts = metadata_dict.get("timestamp", datetime.utcnow().isoformat())
        metadata = EventMetadata(
            correlation_id=metadata_dict.get("correlation_id", ""),
            causation_id=metadata_dict.get("causation_id"),
            timestamp=datetime.fromisoformat(raw_ts),
            user_id=metadata_dict.get("user_id"),
            source=metadata_dict.get("source"),
            traceparent=metadata_dict.get("traceparent"),
            tracestate=metadata_dict.get("tracestate"),
        )

        return EventEnvelope(
            event_id=model.event_id,
            event_type=model.event_type,
            aggregate_id=model.aggregate_id,
            payload=model.payload,
            metadata=metadata,
        )

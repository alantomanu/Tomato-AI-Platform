"""
Idempotency tracker for ensuring duplicate event processing safety.

Implements idempotency tracking to prevent duplicate processing effects
even when events are delivered multiple times (at-least-once delivery).
"""

import hashlib
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.outbox_models import IdempotencyTrackingModel

logger = logging.getLogger(__name__)


class IdempotencyTracker:
    """
    Tracks event processing to ensure idempotent behavior.

    Responsibilities:
    - Record when events are processed
    - Detect duplicate event deliveries
    - Prevent duplicate processing side effects
    - Support consumer-specific tracking
    - Log duplicate deliveries for monitoring
    """

    def __init__(self, session: AsyncSession, consumer_name: str) -> None:
        """
        Initialize idempotency tracker.

        Args:
            session: SQLAlchemy async session
            consumer_name: Name of the consumer (for tracking)
        """
        self.session = session
        self.consumer_name = consumer_name

    async def is_already_processed(self, event_id: str) -> bool:
        """
        Check if event has already been processed.

        Args:
            event_id: Event ID to check

        Returns:
            True if event was already processed
        """
        stmt = select(IdempotencyTrackingModel).where(
            IdempotencyTrackingModel.event_id == event_id,
            IdempotencyTrackingModel.consumer_name == self.consumer_name,
        )

        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def mark_as_processed(
        self,
        event_id: str,
        event_type: str,
        correlation_id: str | None = None,
        result_data: Any = None,
    ) -> None:
        """
        Mark event as successfully processed.

        Args:
            event_id: Event ID
            event_type: Event type
            correlation_id: Correlation ID for tracing
            result_data: Optional result data to hash for verification
        """
        # Check if already exists (duplicate delivery during processing)
        existing = await self.session.execute(
            select(IdempotencyTrackingModel).where(
                IdempotencyTrackingModel.event_id == event_id,
                IdempotencyTrackingModel.consumer_name == self.consumer_name,
            )
        )
        tracking = existing.scalar_one_or_none()

        now = datetime.utcnow()

        if tracking:
            # Update existing record (duplicate delivery)
            tracking.last_processed_at = now
            tracking.processing_count += 1
            logger.warning(
                f"Duplicate event delivery detected: {event_id}",
                extra={
                    "event_id": event_id,
                    "event_type": event_type,
                    "consumer_name": self.consumer_name,
                    "processing_count": tracking.processing_count,
                    "correlation_id": correlation_id,
                },
            )
        else:
            # Create new tracking record
            result_hash = None
            if result_data is not None:
                result_hash = self._hash_result(result_data)

            tracking = IdempotencyTrackingModel(
                event_id=event_id,
                event_type=event_type,
                consumer_name=self.consumer_name,
                correlation_id=correlation_id,
                first_processed_at=now,
                last_processed_at=now,
                processing_count=1,
                status="success",
                result_hash=result_hash,
            )
            self.session.add(tracking)

        await self.session.flush()

        logger.debug(
            f"Event marked as processed: {event_id}",
            extra={
                "event_id": event_id,
                "event_type": event_type,
                "consumer_name": self.consumer_name,
                "correlation_id": correlation_id,
            },
        )

    async def mark_as_failed(
        self,
        event_id: str,
        event_type: str,
        correlation_id: str | None = None,
    ) -> None:
        """
        Mark event processing as failed.

        Args:
            event_id: Event ID
            event_type: Event type
            correlation_id: Correlation ID for tracing
        """
        existing = await self.session.execute(
            select(IdempotencyTrackingModel).where(
                IdempotencyTrackingModel.event_id == event_id,
                IdempotencyTrackingModel.consumer_name == self.consumer_name,
            )
        )
        tracking = existing.scalar_one_or_none()

        now = datetime.utcnow()

        if tracking:
            tracking.last_processed_at = now
            tracking.processing_count += 1
            tracking.status = "failed"
        else:
            tracking = IdempotencyTrackingModel(
                event_id=event_id,
                event_type=event_type,
                consumer_name=self.consumer_name,
                correlation_id=correlation_id,
                first_processed_at=now,
                last_processed_at=now,
                processing_count=1,
                status="failed",
            )
            self.session.add(tracking)

        await self.session.flush()

    async def get_processing_stats(self) -> dict[str, Any]:
        """
        Get processing statistics for monitoring.

        Returns:
            Dictionary with processing stats
        """
        from sqlalchemy import func

        # Total processed
        total = await self.session.execute(
            select(func.count(IdempotencyTrackingModel.id)).where(
                IdempotencyTrackingModel.consumer_name == self.consumer_name
            )
        )

        # Duplicate deliveries
        duplicates = await self.session.execute(
            select(func.count(IdempotencyTrackingModel.id)).where(
                IdempotencyTrackingModel.consumer_name == self.consumer_name,
                IdempotencyTrackingModel.processing_count > 1,
            )
        )

        # Failed processing
        failed = await self.session.execute(
            select(func.count(IdempotencyTrackingModel.id)).where(
                IdempotencyTrackingModel.consumer_name == self.consumer_name,
                IdempotencyTrackingModel.status == "failed",
            )
        )

        return {
            "total_processed": total.scalar_one(),
            "duplicate_deliveries": duplicates.scalar_one(),
            "failed_processing": failed.scalar_one(),
        }

    def _hash_result(self, result_data: Any) -> str:
        """
        Create hash of result data for verification.

        Args:
            result_data: Result data to hash

        Returns:
            SHA256 hash of result data
        """
        import json

        result_str = json.dumps(result_data, sort_keys=True, default=str)
        return hashlib.sha256(result_str.encode()).hexdigest()

"""Repository for email delivery tracking (idempotency)."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import EmailDeliveryTracking


class EmailDeliveryTrackingRepository:
    """
    Repository for tracking email deliveries to ensure idempotency.

    Prevents duplicate email sends by tracking delivery attempts per event_id + recipient.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Initialize repository.

        Args:
            session: SQLAlchemy async session
        """
        self.session = session

    async def is_already_sent(self, event_id: str, recipient: str) -> bool:
        """
        Check if email has already been successfully sent for this event + recipient.

        Args:
            event_id: Event ID that triggered email
            recipient: Email recipient

        Returns:
            True if already sent successfully, False otherwise
        """
        stmt = select(EmailDeliveryTracking).where(
            and_(
                EmailDeliveryTracking.event_id == event_id,
                EmailDeliveryTracking.recipient == recipient,
                EmailDeliveryTracking.status == "delivered",
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_tracking(
        self, event_id: str, recipient: str
    ) -> EmailDeliveryTracking | None:
        """
        Get existing tracking record for event + recipient.

        Args:
            event_id: Event ID
            recipient: Email recipient

        Returns:
            Tracking record or None if not found
        """
        stmt = select(EmailDeliveryTracking).where(
            and_(
                EmailDeliveryTracking.event_id == event_id,
                EmailDeliveryTracking.recipient == recipient,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def record_attempt(
        self,
        event_id: str,
        recipient: str,
        template_key: str,
        correlation_id: str | None = None,
    ) -> EmailDeliveryTracking:
        """
        Record email delivery attempt (creates or updates tracking record).

        Args:
            event_id: Event ID that triggered email
            recipient: Email recipient
            template_key: Email template key
            correlation_id: Optional correlation ID for tracing

        Returns:
            Tracking record
        """
        # Check if tracking already exists
        existing = await self.get_tracking(event_id, recipient)

        if existing:
            # Update existing tracking
            existing.attempt_count += 1
            existing.last_attempt_at = datetime.utcnow()
            existing.status = "pending"
            await self.session.flush()
            return existing
        else:
            # Create new tracking
            tracking = EmailDeliveryTracking(
                id=uuid4(),
                event_id=event_id,
                recipient=recipient,
                template_key=template_key,
                correlation_id=correlation_id,
                status="pending",
                attempt_count=1,
                last_attempt_at=datetime.utcnow(),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            self.session.add(tracking)
            await self.session.flush()
            return tracking

    async def mark_delivered(
        self,
        event_id: str,
        recipient: str,
        provider_message_id: str | None = None,
    ) -> None:
        """
        Mark email as successfully delivered.

        Args:
            event_id: Event ID
            recipient: Email recipient
            provider_message_id: Optional provider message ID
        """
        tracking = await self.get_tracking(event_id, recipient)
        if tracking:
            tracking.status = "delivered"
            tracking.delivered_at = datetime.utcnow()
            tracking.provider_message_id = provider_message_id
            await self.session.flush()

    async def mark_failed(
        self,
        event_id: str,
        recipient: str,
        error: str,
        is_permanent: bool = False,
    ) -> None:
        """
        Mark email delivery as failed.

        Args:
            event_id: Event ID
            recipient: Email recipient
            error: Error message
            is_permanent: Whether failure is permanent (vs transient)
        """
        tracking = await self.get_tracking(event_id, recipient)
        if tracking:
            tracking.status = "failed_permanent" if is_permanent else "failed_transient"
            tracking.failed_at = datetime.utcnow()
            tracking.last_error = error
            await self.session.flush()

    async def get_failed_deliveries(
        self, limit: int = 100, permanent_only: bool = False
    ) -> list[EmailDeliveryTracking]:
        """
        Get failed email deliveries for monitoring.

        Args:
            limit: Maximum number of records to return
            permanent_only: Whether to only return permanent failures

        Returns:
            List of failed tracking records
        """
        stmt = select(EmailDeliveryTracking).order_by(
            EmailDeliveryTracking.failed_at.desc()
        )

        if permanent_only:
            stmt = stmt.where(EmailDeliveryTracking.status == "failed_permanent")
        else:
            stmt = stmt.where(
                EmailDeliveryTracking.status.in_(["failed_transient", "failed_permanent"])
            )

        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_delivery_stats(self) -> dict:
        """
        Get email delivery statistics for monitoring.

        Returns:
            Dictionary with delivery stats
        """
        from sqlalchemy import func

        # Count by status
        stmt = select(
            EmailDeliveryTracking.status,
            func.count(EmailDeliveryTracking.id).label("count"),
        ).group_by(EmailDeliveryTracking.status)

        result = await self.session.execute(stmt)
        status_counts = {row.status: row.count for row in result}

        # Count pending attempts
        stmt = select(func.count(EmailDeliveryTracking.id)).where(
            EmailDeliveryTracking.status == "pending"
        )
        result = await self.session.execute(stmt)
        pending_count = result.scalar_one()

        return {
            "delivered": status_counts.get("delivered", 0),
            "pending": pending_count,
            "failed_transient": status_counts.get("failed_transient", 0),
            "failed_permanent": status_counts.get("failed_permanent", 0),
            "total": sum(status_counts.values()),
        }

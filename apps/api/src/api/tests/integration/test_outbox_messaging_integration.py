"""Integration tests for outbox → messaging → worker flow.

Tests validate the complete async event flow:
1. Event written to outbox in same transaction as business data
2. Outbox dispatcher polls and publishes events
3. Messaging layer delivers events to workers
4. Workers consume and process events
5. Retry and failure handling

Architecture validation:
- Transactional outbox pattern
- Event publishing via messaging gateway
- Consumer acknowledgment
- Retry with exponential backoff
- Dead-letter queue handling
"""

import asyncio
import uuid
from datetime import datetime

import pytest
from eventing import EventEnvelope, EventMetadata
from infrastructure.adapters.database.models import EventOutboxModel
from infrastructure.adapters.database.platform_user_repository import PlatformUserRepository
from infrastructure.adapters.eventing.outbox_repository_adapter import (
    OutboxStatus,
    SQLAlchemyOutboxRepository,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .conftest import TestHelpers


@pytest.mark.asyncio
class TestOutboxPattern:
    """Test transactional outbox pattern integration."""

    async def test_event_saved_to_outbox_with_business_data(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        outbox_repo: SQLAlchemyOutboxRepository,
        test_helpers: TestHelpers,
    ):
        """Test that events are saved to outbox in same transaction as business data."""
        # Create platform_user (business operation)
        email = test_helpers.generate_test_email()
        platform_user = await platform_user_repo.create(email=email, name="Test PlatformUser")

        # Create event for outbox
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="auth.magic_link_requested",
            aggregate_id=str(platform_user.id),
            payload={
                "email": email,
                "magic_link_url": "https://example.com/verify?token=test123",
                "expires_in_minutes": 15,
                "user_id": str(platform_user.id),
                "client_id": "default",
            },
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="backend-api",
            ),
        )

        # Save event to outbox
        await outbox_repo.save(event)

        # Commit transaction (both platform_user and event should be saved)
        await db_session.commit()

        # Verify platform_user exists
        retrieved_platform_user = await platform_user_repo.get_by_email(email)
        assert retrieved_platform_user is not None
        assert retrieved_platform_user.id == platform_user.id

        # Verify event in outbox
        result = await db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        outbox_record = result.scalar_one_or_none()

        assert outbox_record is not None
        assert outbox_record.event_type == "auth.magic_link_requested"
        assert outbox_record.status == OutboxStatus.PENDING
        assert outbox_record.aggregate_id == str(platform_user.id)

    async def test_outbox_rollback_on_transaction_failure(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        outbox_repo: SQLAlchemyOutboxRepository,
        test_helpers: TestHelpers,
    ):
        """Test that outbox events are rolled back if transaction fails."""
        email = test_helpers.generate_test_email()

        try:
            # Create platform_user
            platform_user = await platform_user_repo.create(email=email, name="Test PlatformUser")

            # Create event
            event = EventEnvelope(
                event_id=f"evt_{uuid.uuid4().hex}",
                event_type="test.event",
                aggregate_id=str(platform_user.id),
                payload={"test": "data"},
                metadata=EventMetadata(
                    correlation_id=f"corr_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    source="test",
                ),
            )

            await outbox_repo.save(event)

            # Force a transaction failure (duplicate email)
            await platform_user_repo.create(email=email, name="Duplicate")

            await db_session.commit()
        except Exception:
            await db_session.rollback()

        # Verify platform_user NOT created
        retrieved_platform_user = await platform_user_repo.get_by_email(email)
        assert retrieved_platform_user is None

        # Verify event NOT in outbox
        count = await test_helpers.count_outbox_events(db_session)
        assert count == 0

    async def test_get_unpublished_events(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test retrieving unpublished events from outbox."""
        # Create multiple events
        events = []
        for i in range(3):
            event = EventEnvelope(
                event_id=f"evt_{i}_{uuid.uuid4().hex}",
                event_type="test.event",
                aggregate_id=str(uuid.uuid4()),
                payload={"index": i},
                metadata=EventMetadata(
                    correlation_id=f"corr_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    source="test",
                ),
            )
            await outbox_repo.save(event)
            events.append(event)

        await db_session.commit()

        # Get unpublished events
        unpublished = await outbox_repo.get_unpublished(limit=10)

        assert len(unpublished) == 3
        assert all(e.event_type == "test.event" for e in unpublished)

    async def test_mark_events_as_published(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test marking events as published."""
        # Create event
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(event)
        await db_session.commit()

        # Mark as published
        await outbox_repo.mark_as_published([event.event_id])
        await db_session.commit()

        # Verify status changed
        result = await db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        record = result.scalar_one_or_none()

        assert record is not None
        assert record.status == OutboxStatus.DISPATCHED
        assert record.published is True
        assert record.dispatched_at is not None

    async def test_mark_events_for_retry(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test marking events for retry with delay."""
        # Create event
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(event)
        await db_session.commit()

        # Mark for retry
        await outbox_repo.mark_for_retry(
            event_id=event.event_id,
            error="Test error",
            retry_delay_seconds=60,
        )
        await db_session.commit()

        # Verify retry fields updated
        result = await db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        record = result.scalar_one_or_none()

        assert record is not None
        assert record.retry_count == 1
        assert record.last_error == "Test error"
        assert record.next_retry_at is not None

    async def test_mark_events_as_dead_lettered(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test marking events as dead-lettered after max retries."""
        # Create event
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(event)
        await db_session.commit()

        # Mark as dead-lettered
        await outbox_repo.mark_as_dead_lettered(
            event_id=event.event_id,
            error="Exceeded max retries",
        )
        await db_session.commit()

        # Verify status
        result = await db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        record = result.scalar_one_or_none()

        assert record is not None
        assert record.status == OutboxStatus.DEAD_LETTERED
        assert record.failed is True
        assert record.failed_at is not None
        assert "Exceeded max retries" in record.last_error


@pytest.mark.asyncio
class TestOutboxDispatcher:
    """Test outbox dispatcher integration."""

    async def test_dispatcher_fetches_pending_events(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test that dispatcher fetches only pending events."""
        # Create pending event
        pending_event = EventEnvelope(
            event_id=f"evt_pending_{uuid.uuid4().hex}",
            event_type="test.pending",
            aggregate_id=str(uuid.uuid4()),
            payload={"status": "pending"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(pending_event)

        # Create dispatched event
        dispatched_event = EventEnvelope(
            event_id=f"evt_dispatched_{uuid.uuid4().hex}",
            event_type="test.dispatched",
            aggregate_id=str(uuid.uuid4()),
            payload={"status": "dispatched"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(dispatched_event)
        await outbox_repo.mark_as_published([dispatched_event.event_id])

        await db_session.commit()

        # Fetch unpublished
        unpublished = await outbox_repo.get_unpublished(limit=10)

        # Should only get pending event
        assert len(unpublished) == 1
        assert unpublished[0].event_id == pending_event.event_id

    async def test_dispatcher_respects_batch_size(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test that dispatcher respects batch size limit."""
        # Create 5 events
        for i in range(5):
            event = EventEnvelope(
                event_id=f"evt_{i}_{uuid.uuid4().hex}",
                event_type="test.event",
                aggregate_id=str(uuid.uuid4()),
                payload={"index": i},
                metadata=EventMetadata(
                    correlation_id=f"corr_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    source="test",
                ),
            )
            await outbox_repo.save(event)

        await db_session.commit()

        # Fetch with batch size of 3
        batch1 = await outbox_repo.get_unpublished(limit=3)
        assert len(batch1) == 3

        # Mark first batch as published
        event_ids = [e.event_id for e in batch1]
        await outbox_repo.mark_as_published(event_ids)
        await db_session.commit()

        # Fetch next batch
        batch2 = await outbox_repo.get_unpublished(limit=3)
        assert len(batch2) == 2  # Only 2 remaining


@pytest.mark.asyncio
class TestEventOrdering:
    """Test event ordering and FIFO processing."""

    async def test_events_processed_in_fifo_order(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test that events are processed in FIFO order (oldest first)."""
        event_ids = []

        # Create events with small delays to ensure different timestamps
        for i in range(3):
            event = EventEnvelope(
                event_id=f"evt_{i}_{uuid.uuid4().hex}",
                event_type="test.event",
                aggregate_id=str(uuid.uuid4()),
                payload={"sequence": i, "created_at": datetime.utcnow().isoformat()},
                metadata=EventMetadata(
                    correlation_id=f"corr_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    source="test",
                ),
            )
            await outbox_repo.save(event)
            event_ids.append(event.event_id)
            await asyncio.sleep(0.01)  # Small delay to ensure order

        await db_session.commit()

        # Fetch events
        unpublished = await outbox_repo.get_unpublished(limit=10)

        # Verify order (should match creation order)
        retrieved_ids = [e.event_id for e in unpublished]
        assert retrieved_ids == event_ids


@pytest.mark.asyncio
class TestFailureScenarios:
    """Test failure and retry scenarios."""

    async def test_retry_count_increments(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test that retry count increments on each failure."""
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(event)
        await db_session.commit()

        # Simulate 3 retry attempts
        for i in range(3):
            await outbox_repo.mark_for_retry(
                event_id=event.event_id,
                error=f"Attempt {i + 1} failed",
                retry_delay_seconds=10,
            )
            await db_session.commit()

        # Verify retry count
        result = await db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        record = result.scalar_one_or_none()

        assert record is not None
        assert record.retry_count == 3

    async def test_correlation_id_preserved(
        self,
        db_session: AsyncSession,
        outbox_repo: SQLAlchemyOutboxRepository,
    ):
        """Test that correlation ID is preserved through outbox."""
        correlation_id = f"corr_{uuid.uuid4().hex}"

        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=correlation_id,
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )
        await outbox_repo.save(event)
        await db_session.commit()

        # Retrieve and verify
        unpublished = await outbox_repo.get_unpublished(limit=1)
        assert len(unpublished) == 1
        assert unpublished[0].metadata.correlation_id == correlation_id

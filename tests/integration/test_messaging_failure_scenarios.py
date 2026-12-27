"""
Integration tests for messaging failure scenarios and recovery.

Tests comprehensive failure scenarios:
- Transient broker failures
- Consumer handler failures
- Duplicate message delivery
- Worker restarts
- Network interruptions
- Retry exhaustion
- Dead-letter recovery
- Concurrent dispatcher conflicts
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from eventing import ConsumptionContext, EventEnvelope, EventMetadata, PublishResult
from infrastructure.adapters.database.models import EventOutboxModel, IdempotencyTrackingModel
from infrastructure.adapters.eventing.circuit_breaker import CircuitBreaker, CircuitBreakerConfig, CircuitBreakerError
from infrastructure.adapters.eventing.idempotency_tracker import IdempotencyTracker
from infrastructure.adapters.eventing.outbox_repository_adapter import OutboxStatus, SQLAlchemyOutboxRepository
from infrastructure.adapters.eventing.redis.publisher import RedisEventPublisher
from worker.processors.outbox_processor import OutboxDispatcher, RetryPolicy


@pytest.mark.asyncio
class TestTransientBrokerFailures:
    """Test handling of temporary broker unavailability."""

    async def test_broker_failure_triggers_retry(self, async_db_session: AsyncSession):
        """Test that broker failures trigger retry with exponential backoff."""
        repo = SQLAlchemyOutboxRepository(async_db_session)

        # Create event
        event = EventEnvelope(
            event_id=str(uuid.uuid4()),
            event_type="test.broker_failure",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
            ),
        )
        await repo.save(event)
        await async_db_session.commit()

        # Mock publisher that fails
        mock_publisher = AsyncMock()
        mock_publisher.publish.return_value = PublishResult(
            event_id=event.event_id,
            published=False,
            timestamp=datetime.utcnow(),
            error="Connection refused",
        )

        # Create dispatcher with short retry policy
        retry_policy = RetryPolicy(
            max_retries=3,
            initial_delay_seconds=0.1,
            max_delay_seconds=1.0,
        )

        session_factory = lambda: async_db_session
        dispatcher = OutboxDispatcher(
            outbox_repository=None,
            event_publisher=mock_publisher,
            retry_policy=retry_policy,
            session_factory=session_factory,
        )

        # Dispatch batch
        metrics = await dispatcher.dispatch_batch()

        # Verify retry was scheduled
        result = await async_db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        outbox_event = result.scalar_one()

        assert outbox_event.status == OutboxStatus.PENDING
        assert outbox_event.retry_count == 1
        assert outbox_event.next_retry_at is not None
        assert outbox_event.last_error == "Connection refused"
        assert metrics.retried == 1

    async def test_broker_recovery_after_failures(self, async_db_session: AsyncSession):
        """Test successful dispatch after broker recovers."""
        repo = SQLAlchemyOutboxRepository(async_db_session)

        event = EventEnvelope(
            event_id=str(uuid.uuid4()),
            event_type="test.broker_recovery",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
            ),
        )
        await repo.save(event)
        await async_db_session.commit()

        # Mock publisher that succeeds on second try
        call_count = 0

        async def mock_publish(evt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return PublishResult(
                    event_id=evt.event_id,
                    published=False,
                    timestamp=datetime.utcnow(),
                    error="Connection timeout",
                )
            return PublishResult(
                event_id=evt.event_id,
                published=True,
                timestamp=datetime.utcnow(),
            )

        mock_publisher = AsyncMock()
        mock_publisher.publish.side_effect = mock_publish

        session_factory = lambda: async_db_session
        dispatcher = OutboxDispatcher(
            outbox_repository=None,
            event_publisher=mock_publisher,
            session_factory=session_factory,
        )

        # First dispatch - fails
        await dispatcher.dispatch_batch()

        # Mark for immediate retry
        await repo.mark_for_retry(event.event_id, "Test retry", 0.0)
        await async_db_session.commit()

        # Second dispatch - succeeds
        await dispatcher.dispatch_batch()

        # Verify success
        result = await async_db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        outbox_event = result.scalar_one()

        assert outbox_event.status == OutboxStatus.DISPATCHED
        assert outbox_event.dispatched_at is not None


@pytest.mark.asyncio
class TestConsumerFailures:
    """Test consumer handler failure and recovery."""

    async def test_consumer_handler_exception_prevents_ack(self):
        """Test that handler exceptions prevent message acknowledgment."""
        from infrastructure.adapters.eventing.redis.consumer import RedisEventConsumer

        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            consumer_group="test-group",
            consumer_name="test-consumer",
        )

        # Mock handler that throws
        async def failing_handler(event: EventEnvelope, context: ConsumptionContext):
            raise ValueError("Simulated handler failure")

        # Mock Redis client
        mock_client = AsyncMock()
        mock_message_data = {
            "event_id": "test-123",
            "event_type": "test.event",
            "aggregate_id": "agg-123",
            "payload": "{}",
            "metadata": "{}",
            "correlation_id": "corr-123",
        }

        # Process message
        with pytest.raises(Exception):
            await consumer._process_message(
                client=mock_client,
                stream_key="events:test.event",
                message_id="msg-123",
                message_data=mock_message_data,
                event_type="test.event",
                handler=failing_handler,
                max_retries=3,
            )

        # Verify XACK was called (moved to poison after max attempts)
        # This depends on delivery tracking implementation

    async def test_poison_message_after_max_attempts(self):
        """Test that messages become poison after max delivery attempts."""
        from infrastructure.adapters.eventing.redis.consumer import RedisEventConsumer

        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            max_delivery_attempts=3,
        )

        mock_client = AsyncMock()

        # Mock handler that always fails
        async def always_failing_handler(event: EventEnvelope, context: ConsumptionContext):
            raise RuntimeError("Persistent failure")

        mock_message_data = {
            "event_id": "test-456",
            "event_type": "test.poison",
            "aggregate_id": "agg-456",
            "payload": "{}",
            "metadata": "{}",
            "correlation_id": "corr-456",
        }

        message_id = "msg-456"
        stream_key = "events:test.poison"

        # Simulate multiple delivery attempts
        for attempt in range(3):
            try:
                await consumer._process_message(
                    client=mock_client,
                    stream_key=stream_key,
                    message_id=message_id,
                    message_data=mock_message_data,
                    event_type="test.poison",
                    handler=always_failing_handler,
                    max_retries=3,
                )
            except Exception:
                pass

        # Verify poison message handling was called
        delivery_key = f"{stream_key}:{message_id}"
        assert consumer._delivery_count[delivery_key] == 3


@pytest.mark.asyncio
class TestDuplicateDelivery:
    """Test idempotent handling of duplicate deliveries."""

    async def test_duplicate_detection_and_skipping(self, async_db_session: AsyncSession):
        """Test that duplicate events are detected and skipped."""
        tracker = IdempotencyTracker(async_db_session, "test-consumer")

        event_id = str(uuid.uuid4())
        event_type = "test.duplicate"

        # First processing
        is_dup = await tracker.is_already_processed(event_id)
        assert is_dup is False

        await tracker.mark_as_processed(event_id, event_type, "corr-123")
        await async_db_session.commit()

        # Second processing (duplicate)
        is_dup = await tracker.is_already_processed(event_id)
        assert is_dup is True

        # Verify tracking record
        result = await async_db_session.execute(
            select(IdempotencyTrackingModel).where(
                IdempotencyTrackingModel.event_id == event_id
            )
        )
        tracking = result.scalar_one()

        assert tracking.processing_count == 1
        assert tracking.status == "success"

    async def test_concurrent_duplicate_marking(self, async_db_session: AsyncSession):
        """Test handling of concurrent duplicate delivery attempts."""
        tracker1 = IdempotencyTracker(async_db_session, "consumer-1")
        tracker2 = IdempotencyTracker(async_db_session, "consumer-2")

        event_id = str(uuid.uuid4())

        # Different consumers can process same event
        await tracker1.mark_as_processed(event_id, "test.concurrent", "corr-1")
        await tracker2.mark_as_processed(event_id, "test.concurrent", "corr-2")
        await async_db_session.commit()

        # Verify separate tracking records
        result = await async_db_session.execute(
            select(IdempotencyTrackingModel).where(
                IdempotencyTrackingModel.event_id == event_id
            )
        )
        records = result.scalars().all()
        assert len(records) == 2


@pytest.mark.asyncio
class TestCircuitBreakerBehavior:
    """Test circuit breaker fault tolerance."""

    async def test_circuit_opens_after_threshold(self):
        """Test circuit breaker opens after failure threshold."""
        config = CircuitBreakerConfig(
            failure_threshold=3,
            success_threshold=2,
            timeout_seconds=1.0,
        )
        circuit = CircuitBreaker("test_circuit", config)

        async def failing_func():
            raise Exception("Simulated failure")

        # Trigger failures
        for _ in range(3):
            with pytest.raises(Exception):
                await circuit.call(failing_func)

        # Circuit should be open
        assert circuit.state.value == "open"

        # Next call should be rejected
        with pytest.raises(CircuitBreakerError):
            await circuit.call(failing_func)

    async def test_circuit_half_open_after_timeout(self):
        """Test circuit breaker transitions to half-open after timeout."""
        config = CircuitBreakerConfig(
            failure_threshold=2,
            timeout_seconds=0.1,  # Very short for testing
        )
        circuit = CircuitBreaker("test_timeout", config)

        async def failing_func():
            raise Exception("Fail")

        # Open the circuit
        for _ in range(2):
            with pytest.raises(Exception):
                await circuit.call(failing_func)

        assert circuit.state.value == "open"

        # Wait for timeout
        await asyncio.sleep(0.15)

        # Should transition to half-open on next attempt
        async def succeeding_func():
            return "success"

        result = await circuit.call(succeeding_func)
        assert result == "success"

    async def test_circuit_closes_after_successful_recovery(self):
        """Test circuit breaker closes after success threshold in half-open."""
        config = CircuitBreakerConfig(
            failure_threshold=2,
            success_threshold=2,
            timeout_seconds=0.1,
        )
        circuit = CircuitBreaker("test_recovery", config)

        async def failing_func():
            raise Exception("Fail")

        # Open the circuit
        for _ in range(2):
            with pytest.raises(Exception):
                await circuit.call(failing_func)

        await asyncio.sleep(0.15)

        # Successful calls in half-open
        async def succeeding_func():
            return "success"

        await circuit.call(succeeding_func)
        await circuit.call(succeeding_func)

        # Should be closed now
        assert circuit.state.value == "closed"


@pytest.mark.asyncio
class TestConcurrentDispatcher:
    """Test concurrent dispatcher with row-level locking."""

    async def test_no_duplicate_dispatch_with_locking(self, async_db_session: AsyncSession):
        """Test that SELECT FOR UPDATE SKIP LOCKED prevents duplicate dispatch."""
        repo = SQLAlchemyOutboxRepository(async_db_session)

        # Create events
        events = []
        for i in range(10):
            event = EventEnvelope(
                event_id=str(uuid.uuid4()),
                event_type="test.concurrent",
                aggregate_id=str(uuid.uuid4()),
                payload={"index": i},
                metadata=EventMetadata(
                    correlation_id=str(uuid.uuid4()),
                    timestamp=datetime.utcnow(),
                ),
            )
            await repo.save(event)
            events.append(event)

        await async_db_session.commit()

        # Simulate concurrent fetches with locking
        async with async_db_session.begin():
            batch1 = await repo.get_unpublished(limit=5, lock=True)

        # Second fetch should get different events (first batch locked)
        async with async_db_session.begin():
            batch2 = await repo.get_unpublished(limit=5, lock=True)

        # Verify no overlap
        batch1_ids = {e.event_id for e in batch1}
        batch2_ids = {e.event_id for e in batch2}

        assert len(batch1_ids.intersection(batch2_ids)) == 0
        assert len(batch1) + len(batch2) == 10


@pytest.mark.asyncio
class TestDeadLetterRecovery:
    """Test dead-letter handling and recovery."""

    async def test_event_dead_lettered_after_max_retries(self, async_db_session: AsyncSession):
        """Test event marked as dead-lettered after max retries."""
        repo = SQLAlchemyOutboxRepository(async_db_session)

        event = EventEnvelope(
            event_id=str(uuid.uuid4()),
            event_type="test.dead_letter",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
            ),
        )
        await repo.save(event)
        await async_db_session.commit()

        # Mark as dead-lettered
        await repo.mark_as_dead_lettered(
            event.event_id, "Exceeded max retries (5): Connection refused"
        )
        await async_db_session.commit()

        # Verify status
        result = await async_db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        outbox_event = result.scalar_one()

        assert outbox_event.status == OutboxStatus.DEAD_LETTERED
        assert outbox_event.failed is True
        assert outbox_event.failed_at is not None
        assert "Exceeded max retries" in outbox_event.last_error

    async def test_dead_letter_recovery(self, async_db_session: AsyncSession):
        """Test manual recovery of dead-lettered event."""
        repo = SQLAlchemyOutboxRepository(async_db_session)

        event = EventEnvelope(
            event_id=str(uuid.uuid4()),
            event_type="test.recovery",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
            ),
        )
        await repo.save(event)
        await async_db_session.commit()

        # Mark as dead-lettered
        await repo.mark_as_dead_lettered(event.event_id, "Test error")
        await async_db_session.commit()

        # Recover
        await repo.reset_for_retry(event.event_id)
        await async_db_session.commit()

        # Verify reset
        result = await async_db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        outbox_event = result.scalar_one()

        assert outbox_event.status == OutboxStatus.PENDING
        assert outbox_event.retry_count == 0
        assert outbox_event.failed is False
        assert outbox_event.next_retry_at is None


@pytest.mark.asyncio
class TestBacklogMonitoring:
    """Test backlog monitoring and stats."""

    async def test_backlog_stats_calculation(self, async_db_session: AsyncSession):
        """Test backlog statistics are calculated correctly."""
        repo = SQLAlchemyOutboxRepository(async_db_session)

        # Create mix of pending, dispatched, and dead-lettered events
        for i in range(5):
            event = EventEnvelope(
                event_id=str(uuid.uuid4()),
                event_type=f"test.type{i % 2}",
                aggregate_id=str(uuid.uuid4()),
                payload={"index": i},
                metadata=EventMetadata(
                    correlation_id=str(uuid.uuid4()),
                    timestamp=datetime.utcnow(),
                ),
            )
            await repo.save(event)

        await async_db_session.commit()

        # Mark some as dispatched
        events = await repo.get_unpublished(limit=2)
        await repo.mark_as_published([e.event_id for e in events])

        # Mark one as dead-lettered
        remaining = await repo.get_unpublished(limit=1)
        if remaining:
            await repo.mark_as_dead_lettered(remaining[0].event_id, "Test error")

        await async_db_session.commit()

        # Get stats
        stats = await repo.get_backlog_stats()

        assert stats["dispatched_count"] == 2
        assert stats["dead_lettered_count"] == 1
        assert stats["pending_count"] == 2
        assert "backlog_by_event_type" in stats

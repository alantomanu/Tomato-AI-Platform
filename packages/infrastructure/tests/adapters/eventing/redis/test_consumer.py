"""
Tests for RedisEventConsumer.

Tests event consumption functionality.
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from eventing import ConsumptionContext, EventEnvelope

from infrastructure.adapters.eventing.redis.consumer import RedisEventConsumer


class TestRedisEventConsumer:
    """Test Redis event consumer."""

    def test_initialization(self) -> None:
        """Test consumer initialization."""
        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            consumer_group="test-group",
            consumer_name="test-consumer",
            stream_prefix="test-events",
            block_ms=3000,
            batch_size=5,
        )

        assert consumer.redis_url == "redis://localhost:6379/0"
        assert consumer.consumer_group == "test-group"
        assert consumer.consumer_name == "test-consumer"
        assert consumer.stream_prefix == "test-events"
        assert consumer.block_ms == 3000
        assert consumer.batch_size == 5

    @pytest.mark.asyncio
    async def test_subscribe(self) -> None:
        """Test subscribing to event type."""
        consumer = RedisEventConsumer(redis_url="redis://localhost:6379/0")

        async def test_handler(event: EventEnvelope, context: ConsumptionContext) -> None:
            pass

        subscription_id = await consumer.subscribe("test.event", test_handler)

        assert subscription_id == "test.event"
        assert "test.event" in consumer._subscriptions

    @pytest.mark.asyncio
    async def test_unsubscribe(self) -> None:
        """Test unsubscribing from event type."""
        consumer = RedisEventConsumer(redis_url="redis://localhost:6379/0")

        async def test_handler(event: EventEnvelope, context: ConsumptionContext) -> None:
            pass

        subscription_id = await consumer.subscribe("test.event", test_handler)
        await consumer.unsubscribe(subscription_id)

        assert "test.event" not in consumer._subscriptions

    def test_get_stream_key(self) -> None:
        """Test stream key generation."""
        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            stream_prefix="custom",
        )

        stream_key = consumer._get_stream_key("auth.magic_link_requested")
        assert stream_key == "custom:auth.magic_link_requested"

    def test_extract_event_type(self) -> None:
        """Test extracting event type from stream key."""
        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            stream_prefix="events",
        )

        event_type = consumer._extract_event_type("events:auth.magic_link_requested")
        assert event_type == "auth.magic_link_requested"

    @pytest.mark.asyncio
    async def test_process_message_success(self) -> None:
        """Test successful message processing."""
        consumer = RedisEventConsumer(redis_url="redis://localhost:6379/0")

        handler_called = False
        received_event = None

        async def test_handler(event: EventEnvelope, context: ConsumptionContext) -> None:
            nonlocal handler_called, received_event
            handler_called = True
            received_event = event

        message_data = {
            "version": "1.0",
            "event_id": "evt-001",
            "event_type": "test.event",
            "aggregate_id": "agg-001",
            "payload": '{"key": "value"}',
            "correlation_id": "corr-123",
            "causation_id": "",
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": "",
            "source": "",
        }

        mock_client = MagicMock()
        mock_client.xack = AsyncMock()

        await consumer._process_message(
            client=mock_client,
            stream_key="events:test.event",
            message_id="1234567890-0",
            message_data=message_data,
            event_type="test.event",
            handler=test_handler,
            max_retries=3,
        )

        assert handler_called
        assert received_event is not None
        assert received_event.event_id == "evt-001"
        mock_client.xack.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_message_invalid_format(self) -> None:
        """Test handling of invalid message format."""
        consumer = RedisEventConsumer(redis_url="redis://localhost:6379/0")

        handler_called = False

        async def test_handler(event: EventEnvelope, context: ConsumptionContext) -> None:
            nonlocal handler_called
            handler_called = True

        # Missing required fields
        message_data = {
            "event_id": "evt-001",
            # Missing other required fields
        }

        mock_client = MagicMock()
        mock_client.xack = AsyncMock()

        await consumer._process_message(
            client=mock_client,
            stream_key="events:test.event",
            message_id="1234567890-0",
            message_data=message_data,
            event_type="test.event",
            handler=test_handler,
            max_retries=3,
        )

        # Handler should not be called for invalid message
        assert not handler_called
        # Message should be acknowledged to prevent reprocessing
        mock_client.xack.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_message_handler_failure(self) -> None:
        """After max delivery attempts, poison handling acks so the message is not retried forever."""
        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            max_delivery_attempts=1,
        )

        async def failing_handler(event: EventEnvelope, context: ConsumptionContext) -> None:
            raise Exception("Handler error")

        message_data = {
            "version": "1.0",
            "event_id": "evt-001",
            "event_type": "test.event",
            "aggregate_id": "agg-001",
            "payload": "{}",
            "correlation_id": "corr-123",
            "causation_id": "",
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": "",
            "source": "",
        }

        mock_client = MagicMock()
        mock_client.xack = AsyncMock()
        mock_client.xadd = AsyncMock()

        await consumer._process_message(
            client=mock_client,
            stream_key="events:test.event",
            message_id="1234567890-0",
            message_data=message_data,
            event_type="test.event",
            handler=failing_handler,
            max_retries=3,
        )

        mock_client.xadd.assert_called_once()
        mock_client.xack.assert_called_once()

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_integration_consume(self) -> None:
        """Integration test for consuming from real Redis."""
        consumer = RedisEventConsumer(
            redis_url="redis://localhost:6379/0",
            consumer_group="test-group",
            consumer_name="test-consumer",
        )

        events_received = []

        async def test_handler(event: EventEnvelope, context: ConsumptionContext) -> None:
            events_received.append(event)

        await consumer.subscribe("test.integration", test_handler)

        # This would start the consumer loop
        # await consumer.start()

        # Note: Full integration test requires publishing events first
        # and running consumer in background task

        await consumer.stop()

"""
Tests for RedisEventPublisher.

Tests event publishing functionality.
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from eventing import EventEnvelope, EventMetadata

from infrastructure.adapters.eventing.redis.publisher import RedisEventPublisher


def _wire_connected_client(
    publisher: RedisEventPublisher, mock_client: MagicMock
) -> None:
    """Set connection manager state as if connect() succeeded (avoids patching properties)."""
    publisher._connection_manager._connected = True
    publisher._connection_manager._client = mock_client


class TestRedisEventPublisher:
    """Test Redis event publisher."""

    def test_initialization(self) -> None:
        """Test publisher initialization."""
        publisher = RedisEventPublisher(
            redis_url="redis://localhost:6379/0",
            stream_prefix="test-events",
            max_connections=25,
        )

        assert publisher.redis_url == "redis://localhost:6379/0"
        assert publisher.stream_prefix == "test-events"

    @pytest.mark.asyncio
    async def test_publish_success(self) -> None:
        """Test successful event publishing."""
        publisher = RedisEventPublisher(redis_url="redis://localhost:6379/0")
        mock_client = MagicMock()
        mock_client.xadd = AsyncMock(return_value="1234567890-0")
        _wire_connected_client(publisher, mock_client)

        metadata = EventMetadata(
            correlation_id="corr-123",
            timestamp=datetime.utcnow(),
        )
        event = EventEnvelope(
            event_id="evt-001",
            event_type="test.event",
            aggregate_id="agg-001",
            payload={"key": "value"},
            metadata=metadata,
        )

        result = await publisher.publish(event)

        assert result.published is True
        assert result.event_id == "evt-001"
        assert result.error is None
        mock_client.xadd.assert_called_once()
        assert mock_client.xadd.call_args[0][0] == "events:test.event"

    @pytest.mark.asyncio
    async def test_publish_failure(self) -> None:
        """Test handling of publishing failure."""
        publisher = RedisEventPublisher(redis_url="redis://localhost:6379/0")
        mock_client = MagicMock()
        mock_client.xadd = AsyncMock(side_effect=Exception("Redis error"))
        _wire_connected_client(publisher, mock_client)

        metadata = EventMetadata(
            correlation_id="corr-123",
            timestamp=datetime.utcnow(),
        )
        event = EventEnvelope(
            event_id="evt-001",
            event_type="test.event",
            aggregate_id="agg-001",
            payload={},
            metadata=metadata,
        )

        result = await publisher.publish(event)

        assert result.published is False
        assert result.event_id == "evt-001"
        assert result.error is not None
        assert "Redis error" in result.error

    @pytest.mark.asyncio
    async def test_publish_batch_success(self) -> None:
        """Test successful batch publishing."""
        publisher = RedisEventPublisher(redis_url="redis://localhost:6379/0")
        mock_pipeline = MagicMock()
        mock_pipeline.xadd = MagicMock()
        mock_pipeline.execute = AsyncMock(return_value=[])
        mock_pipeline.__aenter__ = AsyncMock(return_value=mock_pipeline)
        mock_pipeline.__aexit__ = AsyncMock(return_value=None)

        mock_client = MagicMock()
        mock_client.pipeline = MagicMock(return_value=mock_pipeline)
        _wire_connected_client(publisher, mock_client)

        metadata = EventMetadata(
            correlation_id="corr-123",
            timestamp=datetime.utcnow(),
        )
        events = [
            EventEnvelope(
                event_id=f"evt-{i}",
                event_type="test.event",
                aggregate_id="agg-001",
                payload={},
                metadata=metadata,
            )
            for i in range(3)
        ]

        results = await publisher.publish_batch(events)

        assert len(results) == 3
        assert all(r.published for r in results)

    @pytest.mark.asyncio
    async def test_publish_batch_failure(self) -> None:
        """Test batch publishing failure."""
        publisher = RedisEventPublisher(redis_url="redis://localhost:6379/0")
        mock_pipeline = MagicMock()
        mock_pipeline.execute = AsyncMock(side_effect=Exception("Pipeline error"))
        mock_pipeline.__aenter__ = AsyncMock(return_value=mock_pipeline)
        mock_pipeline.__aexit__ = AsyncMock(return_value=None)

        mock_client = MagicMock()
        mock_client.pipeline = MagicMock(return_value=mock_pipeline)
        _wire_connected_client(publisher, mock_client)

        metadata = EventMetadata(
            correlation_id="corr-123",
            timestamp=datetime.utcnow(),
        )
        events = [
            EventEnvelope(
                event_id=f"evt-{i}",
                event_type="test.event",
                aggregate_id="agg-001",
                payload={},
                metadata=metadata,
            )
            for i in range(3)
        ]

        results = await publisher.publish_batch(events)

        assert len(results) == 3
        assert all(not r.published for r in results)
        assert all(r.error is not None and "Pipeline error" in r.error for r in results)

    def test_get_stream_key(self) -> None:
        """Test stream key generation."""
        publisher = RedisEventPublisher(
            redis_url="redis://localhost:6379/0",
            stream_prefix="custom",
        )

        stream_key = publisher._get_stream_key("auth.magic_link_requested")
        assert stream_key == "custom:auth.magic_link_requested"

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_integration_publish(self) -> None:
        """Integration test for publishing to real Redis."""
        publisher = RedisEventPublisher(redis_url="redis://localhost:6379/0")

        await publisher.connect()

        metadata = EventMetadata(
            correlation_id="integration-test",
            timestamp=datetime.utcnow(),
        )

        event = EventEnvelope(
            event_id="int-test-001",
            event_type="test.integration",
            aggregate_id="test-agg",
            payload={"test": "data"},
            metadata=metadata,
        )

        result = await publisher.publish(event)

        assert result.published is True
        assert result.error is None

        await publisher.close()

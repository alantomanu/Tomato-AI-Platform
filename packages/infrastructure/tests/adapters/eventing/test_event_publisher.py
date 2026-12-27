"""
Tests for event publisher adapter.
"""

import pytest

from infrastructure.adapters.eventing.event_publisher_adapter import EventPublisherAdapter


class TestEventPublisherAdapter:
    """Test event publisher adapter."""

    def test_initialization(self) -> None:
        """Test adapter initialization."""
        adapter = EventPublisherAdapter(redis_url="redis://localhost:6379")

        assert adapter.redis_url == "redis://localhost:6379"

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_publish_event(self, sample_domain_event: dict) -> None:
        """Test publishing a single event."""
        adapter = EventPublisherAdapter(redis_url="redis://localhost:6379")

        await adapter.publish(sample_domain_event)

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_publish_batch(self, sample_domain_event: dict) -> None:
        """Test publishing multiple events."""
        adapter = EventPublisherAdapter(redis_url="redis://localhost:6379")
        events = [sample_domain_event, sample_domain_event]

        await adapter.publish_batch(events)

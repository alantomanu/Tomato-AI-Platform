"""
Redis-based event publisher implementation.

Implements the EventPublisher gateway interface from eventing package.
"""

import json
import logging
from datetime import datetime
from typing import Any

from eventing import EventEnvelope, PublishConfig, PublishResult

logger = logging.getLogger(__name__)


class RedisEventPublisher:
    """
    Redis-based event publisher using Redis Streams.

    Responsibilities:
    - Publish domain events to Redis Streams
    - Handle batch publishing with pipelines
    - Ensure message delivery
    - Support event serialization

    Uses Redis Streams (XADD) for reliable, ordered event publishing.
    """

    def __init__(self, redis_url: str) -> None:
        """
        Initialize Redis event publisher.

        Args:
            redis_url: Redis connection URL
        """
        self.redis_url = redis_url
        self._redis_client: Any = None

    async def connect(self) -> None:
        """Initialize Redis connection."""
        if self._redis_client is None:
            try:
                import redis.asyncio as redis
            except ImportError:
                logger.error("redis package not installed. Install with: pip install redis")
                raise

            self._redis_client = redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            logger.info("Redis event publisher connected")

    async def publish(
        self, event: EventEnvelope, config: PublishConfig | None = None
    ) -> PublishResult:
        """
        Publish a single domain event to Redis Stream.

        Args:
            event: Event envelope to publish
            config: Optional publish configuration

        Returns:
            PublishResult with status and metadata
        """
        if self._redis_client is None:
            await self.connect()

        try:
            stream_key = self._get_stream_key(event.event_type)

            # Serialize event to Redis stream entry
            message_data = self._serialize_event(event)

            # Publish to Redis Stream
            await self._redis_client.xadd(stream_key, message_data)

            logger.info(
                f"Published event {event.event_id} of type {event.event_type} to {stream_key}"
            )

            return PublishResult(
                event_id=event.event_id,
                published=True,
                timestamp=datetime.utcnow(),
            )

        except Exception as e:
            logger.error(f"Failed to publish event {event.event_id}: {e}", exc_info=True)
            return PublishResult(
                event_id=event.event_id,
                published=False,
                timestamp=datetime.utcnow(),
                error=str(e),
            )

    async def publish_batch(
        self, events: list[EventEnvelope], config: PublishConfig | None = None
    ) -> list[PublishResult]:
        """
        Publish multiple events in a batch using Redis pipeline.

        Args:
            events: List of event envelopes to publish
            config: Optional publish configuration

        Returns:
            List of PublishResult for each event
        """
        if self._redis_client is None:
            await self.connect()

        results: list[PublishResult] = []

        try:
            # Use Redis pipeline for atomic batch publishing
            async with self._redis_client.pipeline(transaction=False) as pipe:
                for event in events:
                    stream_key = self._get_stream_key(event.event_type)
                    message_data = self._serialize_event(event)
                    pipe.xadd(stream_key, message_data)

                await pipe.execute()

            # All succeeded
            for event in events:
                results.append(
                    PublishResult(
                        event_id=event.event_id,
                        published=True,
                        timestamp=datetime.utcnow(),
                    )
                )

            logger.info(f"Published batch of {len(events)} events")

        except Exception as e:
            logger.error(f"Failed to publish batch: {e}", exc_info=True)
            # Mark all as failed
            for event in events:
                results.append(
                    PublishResult(
                        event_id=event.event_id,
                        published=False,
                        timestamp=datetime.utcnow(),
                        error=str(e),
                    )
                )

        return results

    async def close(self) -> None:
        """Close Redis connection."""
        if self._redis_client:
            await self._redis_client.close()
            self._redis_client = None
            logger.info("Redis event publisher closed")

    def _serialize_event(self, event: EventEnvelope) -> dict[str, str]:
        """
        Serialize event envelope to Redis message format.

        Args:
            event: Event envelope

        Returns:
            Dictionary suitable for XADD command
        """
        return {
            "event_id": event.event_id,
            "event_type": event.event_type,
            "aggregate_id": event.aggregate_id,
            "payload": json.dumps(event.payload),
            "correlation_id": event.metadata.correlation_id,
            "causation_id": event.metadata.causation_id or "",
            "timestamp": event.metadata.timestamp.isoformat(),
            "user_id": event.metadata.user_id or "",
            "source": event.metadata.source or "",
        }

    def _get_stream_key(self, event_type: str) -> str:
        """
        Get Redis stream key for event type.

        Args:
            event_type: Event type (e.g., "auth.magic_link_requested")

        Returns:
            Redis stream key (e.g., "events:auth.magic_link_requested")
        """
        return f"events:{event_type}"

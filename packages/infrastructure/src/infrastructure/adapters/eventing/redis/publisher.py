"""
Redis-based event publisher implementation.

Implements the EventPublisher gateway interface from eventing package.
Uses Redis Streams for reliable, ordered event publishing.
"""

import logging
from datetime import datetime

from eventing import EventEnvelope, PublishConfig, PublishResult

from infrastructure.adapters.eventing.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerError,
)
from infrastructure.adapters.eventing.redis.connection import RedisConnectionManager
from infrastructure.adapters.eventing.redis.serializer import EventSerializer

logger = logging.getLogger(__name__)


class RedisEventPublisher:
    """
    Redis-based event publisher using Redis Streams.

    Responsibilities:
    - Publish domain events to Redis Streams
    - Handle batch publishing with pipelines
    - Ensure message delivery
    - Support event serialization
    - Manage Redis connection lifecycle

    Uses Redis Streams (XADD) for reliable, ordered event publishing.

    Architecture Rules:
    - Must implement EventPublisher gateway interface
    - No business logic
    - Redis-specific code isolated in infrastructure layer
    - Must be replaceable without affecting application layer
    """

    def __init__(
        self,
        redis_url: str,
        stream_prefix: str = "events",
        max_connections: int = 50,
        enable_circuit_breaker: bool = True,
        circuit_breaker_config: CircuitBreakerConfig | None = None,
    ) -> None:
        """
        Initialize Redis event publisher.

        Args:
            redis_url: Redis connection URL
            stream_prefix: Prefix for Redis stream keys (default: "events")
            max_connections: Maximum connections in pool
            enable_circuit_breaker: Whether to enable circuit breaker
            circuit_breaker_config: Circuit breaker configuration
        """
        self.redis_url = redis_url
        self.stream_prefix = stream_prefix

        self._connection_manager = RedisConnectionManager(
            redis_url=redis_url,
            max_connections=max_connections,
        )
        self._serializer = EventSerializer()

        # Circuit breaker for fault tolerance
        self._circuit_breaker: CircuitBreaker | None = None
        if enable_circuit_breaker:
            self._circuit_breaker = CircuitBreaker(
                name="redis_event_publisher",
                config=circuit_breaker_config,
            )

    async def connect(self) -> None:
        """Initialize Redis connection."""
        await self._connection_manager.connect()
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
        if not self._connection_manager.is_connected:
            await self.connect()

        try:
            # Use circuit breaker if enabled
            if self._circuit_breaker:
                await self._circuit_breaker.call(self._publish_single, event)
            else:
                await self._publish_single(event)

            logger.info(
                f"Published event {event.event_id} of type {event.event_type}",
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "correlation_id": event.metadata.correlation_id,
                },
            )

            return PublishResult(
                event_id=event.event_id,
                published=True,
                timestamp=datetime.utcnow(),
            )

        except CircuitBreakerError as e:
            logger.warning(
                f"Circuit breaker prevented publish for event {event.event_id}: {e}",
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "correlation_id": event.metadata.correlation_id,
                },
            )
            return PublishResult(
                event_id=event.event_id,
                published=False,
                timestamp=datetime.utcnow(),
                error=f"Circuit breaker open: {str(e)}",
            )

        except Exception as e:
            logger.error(
                f"Failed to publish event {event.event_id}: {e}",
                exc_info=True,
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "correlation_id": event.metadata.correlation_id,
                },
            )
            return PublishResult(
                event_id=event.event_id,
                published=False,
                timestamp=datetime.utcnow(),
                error=str(e),
            )

    async def _publish_single(self, event: EventEnvelope) -> None:
        """
        Internal method to publish a single event (wrapped by circuit breaker).

        Args:
            event: Event envelope to publish
        """
        client = self._connection_manager.get_client()
        stream_key = self._get_stream_key(event.event_type)

        # Serialize event to Redis stream entry
        message_data = self._serializer.serialize(event)

        # Publish to Redis Stream
        await client.xadd(stream_key, message_data)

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
        if not self._connection_manager.is_connected:
            await self.connect()

        results: list[PublishResult] = []

        try:
            client = self._connection_manager.get_client()

            # Use Redis pipeline for atomic batch publishing
            async with client.pipeline(transaction=False) as pipe:
                for event in events:
                    stream_key = self._get_stream_key(event.event_type)
                    message_data = self._serializer.serialize(event)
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

            logger.info(
                f"Published batch of {len(events)} events",
                extra={"batch_size": len(events)},
            )

        except Exception as e:
            logger.error(
                f"Failed to publish batch: {e}",
                exc_info=True,
                extra={"batch_size": len(events)},
            )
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
        await self._connection_manager.close()
        logger.info("Redis event publisher closed")

    def _get_stream_key(self, event_type: str) -> str:
        """
        Get Redis stream key for event type.

        Uses consistent naming convention: {prefix}:{event_type}

        Args:
            event_type: Event type (e.g., "auth.magic_link_requested")

        Returns:
            Redis stream key (e.g., "events:auth.magic_link_requested")
        """
        return f"{self.stream_prefix}:{event_type}"

    def get_circuit_breaker_stats(self) -> dict[str, any] | None:
        """
        Get circuit breaker statistics.

        Returns:
            Circuit breaker stats or None if disabled
        """
        if self._circuit_breaker:
            return self._circuit_breaker.get_stats()
        return None

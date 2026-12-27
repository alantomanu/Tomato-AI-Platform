"""
Redis-based event consumer implementation.

Implements the EventConsumer gateway interface from eventing package.
Uses Redis Streams with consumer groups for reliable event consumption.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any

from eventing import ConsumptionContext, EventHandler, SubscriptionConfig
from observability.trace_propagation import envelope_trace_context

from infrastructure.adapters.eventing.redis.connection import RedisConnectionManager
from infrastructure.adapters.eventing.redis.serializer import EventSerializer

logger = logging.getLogger(__name__)


class RedisEventConsumer:
    """
    Redis-based event consumer using Redis Streams.

    Responsibilities:
    - Subscribe to event streams by event type
    - Consume events from Redis Streams
    - Dispatch events to registered handlers
    - Handle graceful shutdown
    - Support consumer groups for horizontal scaling
    - Acknowledge successful processing

    Uses Redis Streams XREADGROUP for reliable event consumption
    with automatic message tracking and acknowledgment.

    Architecture Rules:
    - Must implement EventConsumer gateway interface
    - No business logic
    - Redis-specific code isolated in infrastructure layer
    - Must be replaceable without affecting application layer
    """

    def __init__(
        self,
        redis_url: str,
        consumer_group: str = "background-jobs",
        consumer_name: str = "worker-1",
        stream_prefix: str = "events",
        block_ms: int = 5000,
        batch_size: int = 10,
        max_connections: int = 50,
        max_delivery_attempts: int = 5,
        poison_message_stream: str | None = None,
    ) -> None:
        """
        Initialize Redis event consumer.

        Args:
            redis_url: Redis connection URL
            consumer_group: Consumer group name for coordinated consumption
            consumer_name: Unique name for this consumer instance
            stream_prefix: Prefix for Redis stream keys (default: "events")
            block_ms: Blocking timeout for XREAD in milliseconds
            batch_size: Maximum events to fetch per poll
            max_connections: Maximum connections in pool
            max_delivery_attempts: Maximum delivery attempts before dead-lettering
            poison_message_stream: Optional stream for poison messages
        """
        self.redis_url = redis_url
        self.consumer_group = consumer_group
        self.consumer_name = consumer_name
        self.stream_prefix = stream_prefix
        self.block_ms = block_ms
        self.batch_size = batch_size
        self.max_delivery_attempts = max_delivery_attempts
        self.poison_message_stream = poison_message_stream or f"{stream_prefix}:poison"

        # XREADGROUP may block up to block_ms; socket_timeout must be greater or the
        # client raises TimeoutError while Redis is still legitimately waiting for events.
        block_seconds = (block_ms / 1000.0) if block_ms > 0 else 0.0
        read_timeout = block_seconds + 30.0 if block_seconds > 0 else 5.0

        self._connection_manager = RedisConnectionManager(
            redis_url=redis_url,
            max_connections=max_connections,
            socket_timeout=read_timeout,
        )
        self._serializer = EventSerializer()

        self._subscriptions: dict[str, tuple[EventHandler, SubscriptionConfig | None]] = {}
        self._running = False
        self._delivery_count: dict[str, int] = {}

    async def subscribe(
        self,
        event_type: str,
        handler: EventHandler,
        config: SubscriptionConfig | None = None,
    ) -> str:
        """
        Subscribe to events of a specific type.

        Args:
            event_type: Type of events to subscribe to (e.g., "auth.magic_link_requested")
            handler: Handler function to process events
            config: Optional subscription configuration

        Returns:
            Subscription ID (same as event_type for Redis implementation)
        """
        self._subscriptions[event_type] = (handler, config)
        logger.info(
            f"Subscribed to event type: {event_type}",
            extra={"event_type": event_type, "consumer_group": self.consumer_group},
        )
        return event_type

    async def unsubscribe(self, subscription_id: str) -> None:
        """
        Unsubscribe from events.

        Args:
            subscription_id: Event type to unsubscribe from
        """
        if subscription_id in self._subscriptions:
            del self._subscriptions[subscription_id]
            logger.info(
                f"Unsubscribed from event type: {subscription_id}",
                extra={"event_type": subscription_id},
            )

    async def start(self) -> None:
        """
        Start consuming events from Redis Streams.

        Creates consumer groups if they don't exist and begins polling.
        """
        await self._connection_manager.connect()
        client = self._connection_manager.get_client()

        # Create consumer groups for each subscribed event type
        for event_type in self._subscriptions.keys():
            stream_key = self._get_stream_key(event_type)
            try:
                await client.xgroup_create(
                    name=stream_key,
                    groupname=self.consumer_group,
                    id="0",
                    mkstream=True,
                )
                logger.info(
                    f"Created consumer group '{self.consumer_group}' for stream {stream_key}",
                    extra={
                        "consumer_group": self.consumer_group,
                        "stream_key": stream_key,
                    },
                )
            except Exception as e:
                # BUSYGROUP error means group already exists (not an error)
                if "BUSYGROUP" not in str(e):
                    logger.warning(
                        f"Failed to create consumer group for {stream_key}: {e}",
                        extra={
                            "stream_key": stream_key,
                            "error": str(e),
                        },
                    )

        self._running = True
        logger.info(
            f"Event consumer started: {self.consumer_name} in group {self.consumer_group}",
            extra={
                "consumer_name": self.consumer_name,
                "consumer_group": self.consumer_group,
                "subscribed_types": list(self._subscriptions.keys()),
            },
        )

        # Start consumption loop
        await self._consume_loop()

    async def stop(self) -> None:
        """Stop consuming events and close Redis connection."""
        self._running = False
        await self._connection_manager.close()
        logger.info(
            "Event consumer stopped",
            extra={"consumer_name": self.consumer_name},
        )

    async def _consume_loop(self) -> None:
        """
        Main consumption loop.

        Polls Redis Streams for new events and dispatches to handlers.
        Continues until stop() is called.
        """
        while self._running:
            try:
                await self._poll_events()
            except Exception as e:
                logger.error(
                    f"Error in consume loop: {e}",
                    exc_info=True,
                    extra={"consumer_name": self.consumer_name},
                )
                await asyncio.sleep(1)

    async def _poll_events(self) -> None:
        """
        Poll events from all subscribed streams.

        Uses XREADGROUP to read from consumer group with automatic
        message tracking. Messages must be explicitly acknowledged.

        Pending entries (delivered to this consumer but not ACKed — e.g. handler
        error or process crash) are **not** returned by ``">"``; we must read ID
        ``"0"`` first so restarts can pick up in-progress work. Optional
        ``XAUTOCLAIM`` reclaims entries stuck on other consumer names after deploys.
        """
        if not self._subscriptions:
            await asyncio.sleep(0.1)
            return

        client = self._connection_manager.get_client()

        stream_keys = [self._get_stream_key(et) for et in self._subscriptions.keys()]

        try:
            # 1) This consumer's pending list (never covered by ">")
            pending_streams = {sk: "0" for sk in stream_keys}
            pending_results = await client.xreadgroup(
                groupname=self.consumer_group,
                consumername=self.consumer_name,
                streams=pending_streams,
                count=self.batch_size,
                block=0,
            )
            if pending_results:
                await self._dispatch_xreadgroup_batch(client, pending_results)

            # 2) Reclaim pending entries idle on *other* consumers (crash / old consumer name)
            await self._dispatch_autoclaim_batch(client, stream_keys)

            # 3) New messages never delivered to the group
            new_streams = {sk: ">" for sk in stream_keys}
            results = await client.xreadgroup(
                groupname=self.consumer_group,
                consumername=self.consumer_name,
                streams=new_streams,
                count=self.batch_size,
                block=self.block_ms,
            )

            if results:
                await self._dispatch_xreadgroup_batch(client, results)

        except Exception as e:
            logger.error(
                f"Error polling events: {e}",
                exc_info=True,
                extra={"consumer_name": self.consumer_name},
            )

    async def _dispatch_xreadgroup_batch(self, client: Any, results: list) -> None:
        """Process tuples from ``XREADGROUP`` (stream_key, [(id, fields), ...])."""
        for stream_key, messages in results:
            if not messages:
                continue
            event_type = self._extract_event_type(stream_key)
            handler_tuple = self._subscriptions.get(event_type)
            if not handler_tuple:
                logger.warning(
                    f"No handler found for event type: {event_type}",
                    extra={"event_type": event_type},
                )
                continue
            handler, config = handler_tuple
            max_retries = config.max_retries if config else 3
            for message_id, message_data in messages:
                await self._process_message(
                    client=client,
                    stream_key=stream_key,
                    message_id=message_id,
                    message_data=message_data,
                    event_type=event_type,
                    handler=handler,
                    max_retries=max_retries,
                )

    async def _dispatch_autoclaim_batch(self, client: Any, stream_keys: list[str]) -> None:
        """
        Move idle pending messages from other group members to this consumer and process.

        ``min_idle_time`` avoids stealing from a healthy peer still processing.
        """
        min_idle_ms = 120_000
        for stream_key in stream_keys:
            try:
                resp = await client.xautoclaim(
                    name=stream_key,
                    groupname=self.consumer_group,
                    consumername=self.consumer_name,
                    min_idle_time=min_idle_ms,
                    start_id="0-0",
                    count=self.batch_size,
                    justid=False,
                )
            except Exception as e:
                logger.debug(
                    "XAUTOCLAIM skipped for %s: %s",
                    stream_key,
                    e,
                    extra={"stream_key": stream_key},
                )
                continue
            if not resp or len(resp) < 2:
                continue
            claimed = resp[1]
            if not claimed:
                continue
            event_type = self._extract_event_type(stream_key)
            handler_tuple = self._subscriptions.get(event_type)
            if not handler_tuple:
                continue
            handler, config = handler_tuple
            max_retries = config.max_retries if config else 3
            logger.info(
                "Reclaimed %d idle pending message(s) on %s",
                len(claimed),
                stream_key,
                extra={"stream_key": stream_key, "count": len(claimed)},
            )
            for message_id, message_data in claimed:
                await self._process_message(
                    client=client,
                    stream_key=stream_key,
                    message_id=message_id,
                    message_data=message_data,
                    event_type=event_type,
                    handler=handler,
                    max_retries=max_retries,
                )

    async def _process_message(
        self,
        client: any,
        stream_key: str,
        message_id: str,
        message_data: dict[str, str],
        event_type: str,
        handler: EventHandler,
        max_retries: int,
    ) -> None:
        """
        Process a single message from Redis Stream.

        Args:
            client: Redis client
            stream_key: Redis stream key
            message_id: Message ID in stream
            message_data: Message payload
            event_type: Event type
            handler: Handler to process the event
            max_retries: Maximum retry attempts
        """
        try:
            # Validate message format
            if not self._serializer.validate_format(message_data):
                logger.error(
                    f"Invalid message format, skipping: {message_id}",
                    extra={
                        "stream_key": stream_key,
                        "message_id": message_id,
                    },
                )
                # Acknowledge to prevent reprocessing
                await client.xack(stream_key, self.consumer_group, message_id)
                return

            # Deserialize event envelope
            event_envelope = self._serializer.deserialize(message_data)

            # Build consumption context
            retry_count = int(message_data.get("retry_count", "0"))
            context = ConsumptionContext(
                event_id=event_envelope.event_id,
                event_type=event_envelope.event_type,
                correlation_id=event_envelope.metadata.correlation_id,
                causation_id=event_envelope.metadata.causation_id,
                timestamp=event_envelope.metadata.timestamp,
                retry_count=retry_count,
                max_retries=max_retries,
            )

            # Dispatch to handler (continues distributed trace when envelope carries W3C context)
            with envelope_trace_context(event_envelope):
                await handler(event_envelope, context)

            # Acknowledge successful processing
            await client.xack(stream_key, self.consumer_group, message_id)

            logger.info(
                f"Processed event {event_envelope.event_id} of type {event_type}",
                extra={
                    "event_id": event_envelope.event_id,
                    "event_type": event_type,
                    "message_id": message_id,
                    "correlation_id": context.correlation_id,
                },
            )

        except Exception as e:
            logger.error(
                f"Error processing message {message_id} from {stream_key}: {e}",
                exc_info=True,
                extra={
                    "stream_key": stream_key,
                    "message_id": message_id,
                    "event_type": event_type,
                },
            )

            # Track delivery attempts
            delivery_key = f"{stream_key}:{message_id}"
            self._delivery_count[delivery_key] = (
                self._delivery_count.get(delivery_key, 0) + 1
            )

            if self._delivery_count[delivery_key] >= self.max_delivery_attempts:
                # Move to poison message stream
                await self._handle_poison_message(
                    client, stream_key, message_id, message_data, event_type, str(e)
                )
                # Acknowledge to remove from main stream
                await client.xack(stream_key, self.consumer_group, message_id)
                # Clean up delivery count
                del self._delivery_count[delivery_key]
                logger.warning(
                    f"Message moved to poison stream after {self.max_delivery_attempts} attempts",
                    extra={
                        "stream_key": stream_key,
                        "message_id": message_id,
                        "event_type": event_type,
                        "max_attempts": self.max_delivery_attempts,
                    },
                )
            else:
                # Don't acknowledge - will be redelivered
                attempt = self._delivery_count[delivery_key]
                max_att = self.max_delivery_attempts
                logger.info(
                    f"Message will be retried (attempt {attempt}/{max_att})",
                    extra={
                        "stream_key": stream_key,
                        "message_id": message_id,
                        "event_type": event_type,
                        "delivery_count": attempt,
                    },
                )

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

    def _extract_event_type(self, stream_key: str) -> str:
        """
        Extract event type from Redis stream key.

        Args:
            stream_key: Redis stream key (e.g., "events:auth.magic_link_requested")

        Returns:
            Event type (e.g., "auth.magic_link_requested")
        """
        return stream_key.replace(f"{self.stream_prefix}:", "")

    async def _handle_poison_message(
        self,
        client: Any,
        stream_key: str,
        message_id: str,
        message_data: dict[str, str],
        event_type: str,
        error: str,
    ) -> None:
        """
        Handle poison message by moving to dedicated stream.

        Args:
            client: Redis client
            stream_key: Original stream key
            message_id: Message ID
            message_data: Message payload
            event_type: Event type
            error: Error that caused poison classification
        """
        try:
            # Add metadata about the failure
            poison_data = dict(message_data)
            poison_data["original_stream"] = stream_key
            poison_data["original_message_id"] = message_id
            poison_data["failure_reason"] = error
            poison_data["poison_at"] = str(datetime.now())
            poison_data["consumer_name"] = self.consumer_name
            poison_data["delivery_attempts"] = str(self.max_delivery_attempts)

            # Write to poison message stream
            await client.xadd(self.poison_message_stream, poison_data)

            logger.error(
                f"Poison message moved to {self.poison_message_stream}",
                extra={
                    "event_type": event_type,
                    "message_id": message_id,
                    "original_stream": stream_key,
                    "poison_stream": self.poison_message_stream,
                    "error": error,
                },
            )
        except Exception as e:
            logger.error(
                f"Failed to handle poison message: {e}",
                exc_info=True,
                extra={
                    "stream_key": stream_key,
                    "message_id": message_id,
                    "event_type": event_type,
                },
            )

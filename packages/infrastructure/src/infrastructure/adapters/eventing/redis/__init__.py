"""
Redis-based messaging infrastructure.

Implements eventing gateway abstractions using Redis Streams:
- RedisEventPublisher: Publishes events to Redis Streams
- RedisEventConsumer: Consumes events from Redis Streams
- EventSerializer: Serializes/deserializes events
- RedisConnectionManager: Manages Redis connections

All implementations follow the gateway pattern and are fully replaceable.
"""

from infrastructure.adapters.eventing.redis.connection import RedisConnectionManager
from infrastructure.adapters.eventing.redis.consumer import RedisEventConsumer
from infrastructure.adapters.eventing.redis.publisher import RedisEventPublisher
from infrastructure.adapters.eventing.redis.serializer import EventSerializer

__all__ = [
    "RedisEventPublisher",
    "RedisEventConsumer",
    "EventSerializer",
    "RedisConnectionManager",
]

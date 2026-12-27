"""
Event publishing and storage adapters.

Implements eventing gateway interfaces for domain event handling.
"""

from infrastructure.adapters.eventing.event_publisher_adapter import EventPublisherAdapter
from infrastructure.adapters.eventing.event_store_adapter import EventStoreAdapter
from infrastructure.adapters.eventing.outbox_repository_adapter import (
    SQLAlchemyOutboxRepository,
)
from infrastructure.adapters.eventing.redis import (
    EventSerializer,
    RedisConnectionManager,
    RedisEventConsumer,
    RedisEventPublisher,
)

# Legacy alias used by bootstrap factory module name.
OutboxRepositoryAdapter = SQLAlchemyOutboxRepository

__all__ = [
    "EventPublisherAdapter",
    "SQLAlchemyOutboxRepository",
    "OutboxRepositoryAdapter",
    "EventStoreAdapter",
    "RedisEventConsumer",
    "RedisEventPublisher",
    "EventSerializer",
    "RedisConnectionManager",
]

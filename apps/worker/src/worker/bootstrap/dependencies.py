"""Dependency wiring for background-jobs.

Bootstrap composes interfaces and infrastructure implementations only.
It must not contain business logic.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from infrastructure.adapters.eventing.redis import (
    RedisEventConsumer,
    RedisEventPublisher,
)
from py_config import DatabaseSettings
from py_config.database_url import asyncpg_ssl_context, to_asyncpg_database_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from worker.config.settings import ServiceSettings
from worker.consumers.event_dispatcher import EventDispatcher
from worker.handlers.tomato_eval_handler import TomatoEvalRunHandler
from worker.handlers.tomato_shadow_handler import TomatoShadowCompareHandler
from worker.handlers.tomato_trace_handler import TomatoTracePersistenceHandler
from worker.processors.outbox_processor import OutboxDispatcher, RetryPolicy

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WorkerContainer:
    """Runtime container for resolved worker dependencies."""

    settings: ServiceSettings
    event_consumer: RedisEventConsumer
    event_dispatcher: EventDispatcher
    outbox_dispatcher: OutboxDispatcher
    db_engine: Any
    session_factory: Any


def build_container(settings: ServiceSettings) -> WorkerContainer:
    """Assemble worker dependencies without business logic."""
    database_url = to_asyncpg_database_url(settings.database_url)
    db_pool = DatabaseSettings(url=database_url)
    connect_args: dict[str, Any] = {}
    if settings.database_enable_ssl:
        connect_args["ssl"] = asyncpg_ssl_context()
    db_engine = create_async_engine(
        database_url,
        echo=False,
        pool_pre_ping=True,
        pool_size=db_pool.pool_size,
        max_overflow=db_pool.max_overflow,
        pool_timeout=db_pool.pool_timeout,
        pool_recycle=db_pool.pool_recycle,
        connect_args=connect_args,
    )

    session_factory = sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )

    messaging = settings.messaging

    event_publisher = RedisEventPublisher(redis_url=messaging.event_bus_dsn)

    event_dispatcher = EventDispatcher(
        max_retries=3,
        initial_retry_delay=1.0,
        max_retry_delay=60.0,
    )
    event_dispatcher.register(
        "tomato.gateway.request.completed",
        TomatoTracePersistenceHandler(session_factory),
    )
    event_dispatcher.register(
        "tomato.eval.run.requested",
        TomatoEvalRunHandler(session_factory),
    )
    event_dispatcher.register(
        "tomato.shadow.compare.requested",
        TomatoShadowCompareHandler(session_factory),
    )

    event_consumer = RedisEventConsumer(
        redis_url=messaging.event_bus_dsn,
        consumer_group=settings.service_name,
        consumer_name=f"{settings.service_name}-1",
        block_ms=5000,
        batch_size=10,
    )

    retry_policy = RetryPolicy(
        max_retries=messaging.outbox_max_retries,
        initial_delay_seconds=messaging.outbox_initial_retry_delay_seconds,
        max_delay_seconds=messaging.outbox_max_retry_delay_seconds,
        backoff_multiplier=messaging.outbox_retry_backoff_multiplier,
    )

    outbox_dispatcher = OutboxDispatcher(
        outbox_repository=None,
        event_publisher=event_publisher,
        retry_policy=retry_policy,
        batch_size=messaging.outbox_batch_size,
        poll_interval=messaging.outbox_poll_interval_seconds,
        session_factory=session_factory,
    )

    logger.info("Worker container ready (email delivery disabled)")

    return WorkerContainer(
        settings=settings,
        event_consumer=event_consumer,
        event_dispatcher=event_dispatcher,
        outbox_dispatcher=outbox_dispatcher,
        db_engine=db_engine,
        session_factory=session_factory,
    )

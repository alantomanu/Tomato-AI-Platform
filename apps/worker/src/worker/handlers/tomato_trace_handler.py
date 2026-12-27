"""Persist gateway traces, provider attempts, and usage from the async queue."""

from __future__ import annotations

import logging

from eventing import ConsumptionContext, EventEnvelope
from infrastructure.tomato.persistence import SqlAlchemyTracePersistence
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)


class TomatoTracePersistenceHandler:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __call__(self, event: EventEnvelope, context: ConsumptionContext) -> None:
        payload = event.payload if isinstance(event.payload, dict) else {}
        request_id = payload.get("request_id")
        if not request_id or not payload.get("team_id"):
            raise ValueError("trace event is missing request_id or team_id")
        async with self._session_factory() as session:
            try:
                await SqlAlchemyTracePersistence(session).persist_completed_request(payload)
                await session.commit()
            except Exception:
                await session.rollback()
                logger.exception(
                    "Failed to persist gateway trace",
                    extra={"request_id": request_id, "event_id": event.event_id},
                )
                raise
        logger.info(
            "Persisted gateway trace",
            extra={"request_id": request_id, "event_id": context.event_id},
        )

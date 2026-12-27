"""Compare live gateway answers with a candidate model after the response."""

from __future__ import annotations

import logging
import time
from decimal import Decimal
from typing import Any

from application.tomato.ports import ProviderError
from eventing import ConsumptionContext, EventEnvelope
from infrastructure.database.tomato_models import Provider, ProviderModel
from infrastructure.tomato.advanced_store import SqlAlchemyShadowRepository
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from worker.handlers.tomato_provider_adapters import load_tomato_provider_adapters

logger = logging.getLogger(__name__)


class TomatoShadowCompareHandler:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __call__(self, event: EventEnvelope, context: ConsumptionContext) -> None:
        payload = event.payload if isinstance(event.payload, dict) else {}
        candidate_model = str(payload.get("candidate_model") or "")
        if not payload.get("team_id") or not candidate_model:
            raise ValueError("shadow event is missing team_id or candidate_model")
        started = time.perf_counter()
        status = "completed"
        candidate_output = ""
        error_code = None
        candidate_provider = None
        try:
            adapter, model_name, candidate_provider = await self._resolve_adapter(candidate_model)
            result = await adapter.complete(
                model=model_name,
                request={"messages": _shadow_messages(payload.get("messages"))},
                timeout_seconds=30,
            )
            candidate_output = result.content or ""
        except Exception as exc:
            status = "failed"
            error_code = _shadow_error_code(exc)
            logger.exception(
                "Shadow comparison failed",
                extra={
                    "request_id": payload.get("request_id"),
                    "event_id": context.event_id,
                    "error_code": error_code,
                    "candidate_model": candidate_model,
                },
            )
        latency_ms = int((time.perf_counter() - started) * 1000)
        live_output = str(payload.get("live_output") or "")
        metadata: dict[str, Any] = {"candidate_output": candidate_output[:500]}
        if candidate_provider:
            metadata["candidate_provider"] = candidate_provider
        if error_code:
            metadata["error_code"] = error_code
        async with self._session_factory() as session:
            await SqlAlchemyShadowRepository(session).record(
                {
                    "team_id": payload["team_id"],
                    "request_id": payload.get("request_id"),
                    "live_model": payload.get("live_model"),
                    "candidate_model": candidate_model,
                    "live_latency_ms": payload.get("live_latency_ms"),
                    "candidate_latency_ms": latency_ms,
                    "live_cost_inr": payload.get("live_cost_inr"),
                    "candidate_cost_inr": str(Decimal("0")),
                    "outputs_match": live_output.strip() == candidate_output.strip()
                    if status == "completed"
                    else None,
                    "status": status,
                    "metadata": metadata,
                }
            )
            await session.commit()

    async def _resolve_adapter(self, candidate_model: str) -> tuple[Any, str, str]:
        adapters = load_tomato_provider_adapters(
            fake_gemini_content="shadow-gemini",
            fake_groq_content="shadow-groq",
        )
        async with self._session_factory() as session:
            model = await session.scalar(
                select(ProviderModel).where(ProviderModel.model_name == candidate_model)
            )
            if model is None:
                raise RuntimeError("shadow candidate is not in the catalogue")
            provider = await session.get(Provider, model.provider_id)
            if provider is None or provider.slug not in adapters:
                raise RuntimeError("no adapter for shadow candidate")
            return adapters[provider.slug], model.model_name, provider.slug


def _shadow_messages(raw: Any) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return messages
    for item in raw:
        if not isinstance(item, dict):
            continue
        content = item.get("content")
        messages.append(
            {
                "role": str(item.get("role") or "user"),
                "content": "" if content is None else str(content),
            }
        )
    return messages


def _shadow_error_code(exc: Exception) -> str:
    if isinstance(exc, ProviderError):
        return exc.category
    if isinstance(exc, RuntimeError):
        return "adapter_unavailable"
    return "shadow_failed"

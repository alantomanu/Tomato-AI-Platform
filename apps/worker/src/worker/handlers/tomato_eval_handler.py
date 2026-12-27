"""Run prompt/model comparison jobs off the gateway hot path."""

from __future__ import annotations

import logging
import os
import time
from decimal import Decimal
from typing import Any
from uuid import UUID

from domain.tomato.guardrails import interpolate_prompt
from eventing import ConsumptionContext, EventEnvelope
from infrastructure.database.tomato_models import PromptVersion, Provider, ProviderModel
from infrastructure.tomato.advanced_store import SqlAlchemyEvalJobRepository
from infrastructure.tomato.providers import FakeChatProvider, GeminiChatProvider, GroqChatProvider
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)


class TomatoEvalRunHandler:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __call__(self, event: EventEnvelope, context: ConsumptionContext) -> None:
        payload = event.payload if isinstance(event.payload, dict) else {}
        run_id = payload.get("run_id")
        if not run_id:
            raise ValueError("eval event is missing run_id")
        async with self._session_factory() as session:
            repo = SqlAlchemyEvalJobRepository(session)
            work = await repo.load_run_work(UUID(str(run_id)))
            if work is None:
                return
            await repo.mark_run(UUID(str(run_id)), status="running")
            await session.commit()
        try:
            await self._execute(UUID(str(run_id)))
        except Exception as exc:
            async with self._session_factory() as session:
                await SqlAlchemyEvalJobRepository(session).mark_run(
                    UUID(str(run_id)), status="failed", error_summary="eval run failed"
                )
                await session.commit()
            logger.exception("Eval run failed", extra={"run_id": run_id, "event_id": context.event_id})
            raise exc

    async def _execute(self, run_id: UUID) -> None:
        async with self._session_factory() as session:
            repo = SqlAlchemyEvalJobRepository(session)
            work = await repo.load_run_work(run_id)
            if work is None:
                return
            config = work["configuration"] or {}
            version_ids = [UUID(str(item)) for item in config.get("prompt_version_ids") or []]
            model_names = [str(item) for item in config.get("model_names") or []]
            versions = []
            for version_id in version_ids:
                version = await session.get(PromptVersion, version_id)
                if version is not None:
                    versions.append(version)
            models = (
                await session.scalars(select(ProviderModel).where(ProviderModel.model_name.in_(model_names)))
            ).all()
            providers = {row.id: row for row in (await session.scalars(select(Provider))).all()}
            adapters = _adapters()
            for case in work["cases"]:
                for version in versions:
                    for model in models:
                        provider_row = providers.get(model.provider_id)
                        adapter = adapters.get(provider_row.slug) if provider_row else None
                        started = time.perf_counter()
                        status = "success"
                        error_message = None
                        content = ""
                        input_tokens = 0
                        output_tokens = 0
                        try:
                            if adapter is None:
                                raise RuntimeError("provider adapter missing")
                            messages = _messages_for(case["input_data"], version)
                            result = await adapter.complete(
                                model=model.model_name,
                                request={"messages": messages},
                                timeout_seconds=30,
                            )
                            content = result.content or ""
                            input_tokens = int(result.input_tokens or 0)
                            output_tokens = int(result.output_tokens or 0)
                        except Exception:
                            status = "failed"
                            error_message = "provider call failed"
                        latency_ms = int((time.perf_counter() - started) * 1000)
                        accuracy = _accuracy(content, case.get("expected_output"))
                        await repo.add_result(
                            {
                                "eval_run_id": str(run_id),
                                "eval_case_id": case["id"],
                                "model_id": str(model.id),
                                "prompt_version_id": str(version.id),
                                "actual_output": {"content": content},
                                "accuracy_score": accuracy,
                                "latency_ms": latency_ms,
                                "input_tokens": input_tokens,
                                "output_tokens": output_tokens,
                                "cost_amount": str(
                                    (Decimal(input_tokens + output_tokens) / Decimal(1_000_000))
                                    * Decimal("0.10")
                                ),
                                "currency": "USD",
                                "status": status,
                                "error_message": error_message,
                            }
                        )
            await repo.mark_run(run_id, status="completed")
            await session.commit()


def _adapters() -> dict[str, Any]:
    if (os.getenv("TOMATO_USE_FAKE_PROVIDERS") or "").lower() in {"1", "true", "yes"}:
        return {
            "gemini": FakeChatProvider("gemini", content="refund approved"),
            "groq": FakeChatProvider("groq", content="refund approved"),
        }
    adapters: dict[str, Any] = {}
    gemini = (os.getenv("GEMINI_API_KEY") or os.getenv("API_GEMINI_API_KEY") or "").strip()
    groq = (os.getenv("GROQ_API_KEY") or "").strip()
    if gemini:
        adapters["gemini"] = GeminiChatProvider(gemini)
    if groq:
        adapters["groq"] = GroqChatProvider(groq)
    return adapters


def _messages_for(input_data: dict[str, Any], version: PromptVersion) -> list[dict[str, str]]:
    variables = input_data.get("variables") if isinstance(input_data.get("variables"), dict) else {}
    messages: list[dict[str, str]] = []
    if version.system_prompt:
        messages.append(
            {"role": "system", "content": interpolate_prompt(version.system_prompt, variables)}
        )
    user = input_data.get("input") or input_data.get("question") or version.user_template or ""
    if version.user_template and not input_data.get("input"):
        user = interpolate_prompt(version.user_template, variables)
    messages.append({"role": "user", "content": str(user)})
    return messages


def _accuracy(content: str, expected: dict[str, Any] | None) -> float:
    if not expected:
        return 1.0 if content.strip() else 0.0
    target = str(expected.get("content") or expected.get("answer") or expected.get("text") or "")
    if not target:
        return 1.0 if content.strip() else 0.0
    return 1.0 if target.casefold() in content.casefold() else 0.0

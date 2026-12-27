"""Shadow candidate calls stay on the catalogue provider."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from eventing import ConsumptionContext, EventEnvelope, EventMetadata
from infrastructure.tomato.providers import FakeChatProvider

from worker.handlers.tomato_shadow_handler import TomatoShadowCompareHandler, _shadow_messages


class _Session:
    def __init__(self, model: Any, provider: Any) -> None:
        self._model = model
        self._provider = provider

    async def __aenter__(self) -> _Session:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def scalar(self, _statement: object) -> Any:
        return self._model

    async def get(self, _model: object, _pk: object) -> Any:
        return self._provider

    async def commit(self) -> None:
        return None


class _RecordingRepo:
    rows: list[dict[str, Any]] = []

    def __init__(self, _session: object) -> None:
        return None

    async def record(self, payload: dict[str, Any]) -> None:
        self.rows.append(payload)


def _event(candidate_model: str) -> EventEnvelope:
    return EventEnvelope(
        event_id="evt-1",
        event_type="tomato.shadow.compare.requested",
        aggregate_id="req-1",
        payload={
            "team_id": str(uuid4()),
            "request_id": "req-1",
            "live_model": "gemini-3.5-flash",
            "candidate_model": candidate_model,
            "live_latency_ms": 12,
            "live_cost_inr": "0.01",
            "live_output": "live-answer",
            "messages": [{"role": "user", "content": None}],
        },
        metadata=EventMetadata(correlation_id="corr-1", timestamp=datetime.now(UTC)),
    )


def _context() -> ConsumptionContext:
    return ConsumptionContext(
        event_id="evt-1",
        event_type="tomato.shadow.compare.requested",
        correlation_id="corr-1",
        timestamp=datetime.now(UTC),
        retry_count=0,
        max_retries=3,
    )


def test_shadow_messages_coerce_null_content() -> None:
    assert _shadow_messages([{"role": "user", "content": None}]) == [
        {"role": "user", "content": ""}
    ]


@pytest.mark.asyncio
async def test_shadow_uses_catalogue_provider_and_completes(monkeypatch: pytest.MonkeyPatch) -> None:
    groq = FakeChatProvider("groq", content="shadow-groq")
    gemini = FakeChatProvider("gemini", content="shadow-gemini")
    provider_id = uuid4()
    model = SimpleNamespace(provider_id=provider_id, model_name="openai/gpt-oss-20b")
    provider = SimpleNamespace(slug="groq")
    _RecordingRepo.rows = []
    monkeypatch.setattr(
        "worker.handlers.tomato_shadow_handler.load_tomato_provider_adapters",
        lambda **_kwargs: {"gemini": gemini, "groq": groq},
    )
    monkeypatch.setattr(
        "worker.handlers.tomato_shadow_handler.SqlAlchemyShadowRepository",
        _RecordingRepo,
    )
    handler = TomatoShadowCompareHandler(lambda: _Session(model, provider))  # type: ignore[arg-type]
    await handler(_event("openai/gpt-oss-20b"), _context())
    assert groq.calls == 1
    assert gemini.calls == 0
    assert groq.last_request == {"messages": [{"role": "user", "content": ""}]}
    assert _RecordingRepo.rows[0]["status"] == "completed"
    assert _RecordingRepo.rows[0]["metadata"]["candidate_provider"] == "groq"


@pytest.mark.asyncio
async def test_shadow_does_not_send_groq_models_to_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    gemini = FakeChatProvider("gemini", content="shadow-gemini")
    provider_id = uuid4()
    model = SimpleNamespace(provider_id=provider_id, model_name="openai/gpt-oss-20b")
    provider = SimpleNamespace(slug="groq")
    _RecordingRepo.rows = []
    monkeypatch.setattr(
        "worker.handlers.tomato_shadow_handler.load_tomato_provider_adapters",
        lambda **_kwargs: {"gemini": gemini},
    )
    monkeypatch.setattr(
        "worker.handlers.tomato_shadow_handler.SqlAlchemyShadowRepository",
        _RecordingRepo,
    )
    handler = TomatoShadowCompareHandler(lambda: _Session(model, provider))  # type: ignore[arg-type]
    await handler(_event("openai/gpt-oss-20b"), _context())
    assert gemini.calls == 0
    assert _RecordingRepo.rows[0]["status"] == "failed"
    assert _RecordingRepo.rows[0]["metadata"]["error_code"] == "adapter_unavailable"

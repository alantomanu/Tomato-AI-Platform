"""Operator trace and usage list validation."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from domain.tomato.errors import TomatoValidationError

from application.tomato.dashboard import TomatoDashboard


class _DashboardRepo:
    def __init__(self) -> None:
        self.trace_kwargs: dict[str, Any] | None = None
        self.usage_kwargs: dict[str, Any] | None = None

    async def list_traces(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.trace_kwargs = kwargs
        return [{"request_id": "req-1"}]

    async def list_usage(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.usage_kwargs = kwargs
        return [{"id": "u1"}]


@pytest.mark.asyncio
async def test_traces_pass_allowlisted_filters() -> None:
    repo = _DashboardRepo()
    team_id = uuid4()
    result = await TomatoDashboard(repo).traces(  # type: ignore[arg-type]
        search="  gpt  ",
        team_id=team_id,
        provider="groq",
        status="failed",
        cache_hit=False,
        fallback=True,
        sort="latency_desc",
    )
    assert result["traces"][0]["request_id"] == "req-1"
    assert repo.trace_kwargs is not None
    assert repo.trace_kwargs["search"] == "gpt"
    assert repo.trace_kwargs["team_id"] == team_id
    assert repo.trace_kwargs["status"] == "failed"
    assert repo.trace_kwargs["sort"] == "latency_desc"
    assert repo.trace_kwargs["limit"] == 100


@pytest.mark.asyncio
async def test_traces_reject_unknown_sort() -> None:
    with pytest.raises(TomatoValidationError):
        await TomatoDashboard(_DashboardRepo()).traces(sort="password")  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_usage_pass_allowlisted_filters() -> None:
    repo = _DashboardRepo()
    result = await TomatoDashboard(repo).usage(  # type: ignore[arg-type]
        search="refund",
        usage_source="provider_reported",
        sort="spend_desc",
    )
    assert result["usage"][0]["id"] == "u1"
    assert repo.usage_kwargs is not None
    assert repo.usage_kwargs["search"] == "refund"
    assert repo.usage_kwargs["sort"] == "spend_desc"
    assert repo.usage_kwargs["limit"] == 50


@pytest.mark.asyncio
async def test_usage_reject_unknown_source() -> None:
    with pytest.raises(TomatoValidationError):
        await TomatoDashboard(_DashboardRepo()).usage(usage_source="guess")  # type: ignore[arg-type]

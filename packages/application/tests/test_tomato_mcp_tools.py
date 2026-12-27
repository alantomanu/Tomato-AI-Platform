"""MCP spend tools over a fake dashboard repository."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from domain.tomato.errors import TomatoValidationError

from application.tomato.dashboard import TomatoDashboard
from application.tomato.mcp_tools import TomatoMcpTools


class _DashboardRepo:
    def __init__(self) -> None:
        self.windows: list[tuple[datetime, datetime]] = []

    async def overview(self) -> dict[str, Any]:
        return {"p95_latency_ms": 12, "error_rate": 0, "spend_inr": "3.5"}

    async def spend_by_team_between(self, start: datetime, end: datetime) -> list[dict[str, Any]]:
        self.windows.append((start, end))
        return [
            {"team_id": "t1", "team_name": "Support", "spend_inr": "4.20", "total_tokens": 90},
            {"team_id": "t2", "team_name": "Refunds", "spend_inr": "1.10", "total_tokens": 20},
        ]


@pytest.mark.asyncio
async def test_top_spending_team_defaults_to_yesterday() -> None:
    repo = _DashboardRepo()
    tools = TomatoMcpTools(TomatoDashboard(repo))  # type: ignore[arg-type]
    result = await tools.call("top_spending_team", {})
    assert result["team"]["team_name"] == "Support"
    assert "Support spent the most" in result["answer"]
    assert repo.windows


@pytest.mark.asyncio
async def test_unknown_tool_is_rejected() -> None:
    tools = TomatoMcpTools(TomatoDashboard(_DashboardRepo()))  # type: ignore[arg-type]
    with pytest.raises(TomatoValidationError):
        await tools.call("drop_tables", {})


@pytest.mark.asyncio
async def test_gateway_health_returns_overview() -> None:
    tools = TomatoMcpTools(TomatoDashboard(_DashboardRepo()))  # type: ignore[arg-type]
    result = await tools.call("gateway_health", {})
    assert result["p95_latency_ms"] == 12

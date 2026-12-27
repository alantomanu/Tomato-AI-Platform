"""Read-only MCP tools over Tomato spend and gateway health."""

from __future__ import annotations

from typing import Any

from domain.tomato.errors import TomatoValidationError
from domain.tomato.spend_window import SPEND_TIMEZONE, resolve_spend_window

from application.tomato.dashboard import TomatoDashboard

_TOOLS = (
    {
        "name": "top_spending_team",
        "description": "Return the team that spent the most on a given day. Defaults to yesterday in Asia/Kolkata.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {
                    "type": "string",
                    "description": "YYYY-MM-DD, today, or yesterday. Defaults to yesterday.",
                }
            },
        },
    },
    {
        "name": "spend_by_team",
        "description": "Return INR spend and tokens by team for a date or inclusive date range.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Single day: YYYY-MM-DD, today, or yesterday."},
                "from": {"type": "string", "description": "Inclusive start date YYYY-MM-DD."},
                "to": {"type": "string", "description": "Inclusive end date YYYY-MM-DD."},
            },
        },
    },
    {
        "name": "gateway_health",
        "description": "Return gateway p50/p95 latency, error rate, cache hit rate, and total spend.",
        "inputSchema": {"type": "object", "properties": {}},
    },
)


class TomatoMcpTools:
    def __init__(self, dashboard: TomatoDashboard) -> None:
        self._dashboard = dashboard

    def list_tools(self) -> list[dict[str, Any]]:
        return [dict(tool) for tool in _TOOLS]

    async def call(self, name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
        args = arguments or {}
        if name == "top_spending_team":
            return await self._top_spending_team(args)
        if name == "spend_by_team":
            return await self._spend_by_team(args)
        if name == "gateway_health":
            return await self._dashboard.overview()
        raise TomatoValidationError("unknown MCP tool", code="unknown_tool")

    async def _top_spending_team(self, args: dict[str, Any]) -> dict[str, Any]:
        report = await self._spend_by_team({"date": args.get("date") or "yesterday"})
        teams = report["teams"]
        winner = teams[0] if teams else None
        return {
            "date": report["from"],
            "timezone": report["timezone"],
            "team": winner,
            "answer": (
                f"{winner['team_name']} spent the most on {report['from']}: ₹{winner['spend_inr']}"
                if winner
                else f"No team spend recorded on {report['from']}"
            ),
        }

    async def _spend_by_team(self, args: dict[str, Any]) -> dict[str, Any]:
        start, end, local_start, local_end = resolve_spend_window(
            day=_optional_str(args.get("date")),
            start_day=_optional_str(args.get("from")),
            end_day=_optional_str(args.get("to")),
        )
        teams = await self._dashboard.spend_by_team(start, end)
        return {
            "from": local_start.isoformat(),
            "to": local_end.isoformat(),
            "timezone": str(SPEND_TIMEZONE),
            "teams": teams,
        }


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None

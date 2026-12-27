"""Evaluator helper use cases. HTTP layer gates these behind TOMATO_EVAL_HOOKS."""

from __future__ import annotations

import uuid
from decimal import Decimal

from application.tomato.ports import EvalRepository
from application.tomato.teams import TeamManagement


class EvalHooks:
    def __init__(self, teams: TeamManagement, evals: EvalRepository) -> None:
        self._teams = teams
        self._evals = evals

    async def create_team(
        self,
        *,
        rpm: int | None,
        budget_inr: float | None,
        blocked_topics: list[str] | None,
    ) -> dict[str, str]:
        slug = f"eval-{uuid.uuid4().hex[:10]}"
        team = await self._teams.create_team(
            name="eval-team", slug=slug, description="Evaluator team"
        )
        team_id = uuid.UUID(team["id"])
        key = await self._teams.create_api_key(team_id, "eval")
        await self._evals.apply_eval_limits(
            team_id,
            rpm=rpm,
            budget_inr=Decimal(str(budget_inr)) if budget_inr is not None else None,
            blocked_topics=blocked_topics,
        )
        return {"api_key": key["api_key"]}

    async def list_providers(self) -> dict[str, list[str]]:
        return {"providers": await self._evals.list_active_provider_slugs()}

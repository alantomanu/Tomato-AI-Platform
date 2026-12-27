"""Evaluator helper endpoints. Disabled unless TOMATO_EVAL_HOOKS is on."""

from __future__ import annotations

from typing import Annotated

from application.tomato.eval_hooks import EvalHooks
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.tomato.runtime import tomato_settings
from api.wiring.tomato_dependencies import get_eval_hooks

router = APIRouter(prefix="/api/eval", tags=["tomato-eval"])


class EvalTeamBody(BaseModel):
    rpm: int | None = Field(default=None, gt=0)
    budget_inr: float | None = Field(default=None, ge=0)
    blocked_topics: list[str] | None = None


def _require_eval_hooks() -> None:
    if not tomato_settings().eval_hooks_enabled:
        raise HTTPException(status_code=404, detail="Not found")


@router.post("/team")
async def create_eval_team(
    hooks: Annotated[EvalHooks, Depends(get_eval_hooks)],
    body: EvalTeamBody | None = None,
) -> dict:
    _require_eval_hooks()
    payload = body or EvalTeamBody()
    return await hooks.create_team(
        rpm=payload.rpm,
        budget_inr=payload.budget_inr,
        blocked_topics=payload.blocked_topics,
    )


@router.get("/providers")
async def list_eval_providers(
    hooks: Annotated[EvalHooks, Depends(get_eval_hooks)],
) -> dict:
    _require_eval_hooks()
    return await hooks.list_providers()

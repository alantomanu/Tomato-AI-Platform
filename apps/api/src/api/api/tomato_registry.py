"""Prompt registry, eval runs, guardrails, and shadow report routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from application.tomato.registry import EvalControl, PromptRegistry
from domain.tomato.errors import TomatoValidationError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.tomato.runtime import tomato_settings
from api.wiring.tomato_dependencies import (
    SessionDep,
    get_eval_control,
    get_guardrails,
    get_prompt_registry,
    get_shadow_report,
)

router = APIRouter(prefix="/tomato", tags=["tomato-registry"])


class PromptBody(BaseModel):
    team_id: UUID
    name: str = Field(min_length=1, max_length=150)
    slug: str = Field(min_length=1, max_length=150)
    description: str | None = None


class PromptVersionBody(BaseModel):
    system_prompt: str | None = None
    user_template: str | None = None
    variables: dict[str, Any] | None = None


class PromoteBody(BaseModel):
    version_id: UUID


class DatasetBody(BaseModel):
    team_id: UUID
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    cases: list[dict[str, Any]]


class EvalRunBody(BaseModel):
    team_id: UUID
    dataset_id: UUID
    name: str = Field(min_length=1, max_length=150)
    prompt_version_ids: list[str]
    model_names: list[str]


class GuardrailBody(BaseModel):
    blocked_topics: list[str] = Field(default_factory=list)
    cache_enabled: bool = True
    cache_ttl_seconds: int = Field(default=300, ge=1, le=86400)
    cache_similarity_threshold: float = Field(default=0.92, ge=0, le=1)
    shadow_enabled: bool = False
    shadow_model: str | None = None


def _require_mutations() -> None:
    if not tomato_settings().admin_mutations_enabled:
        raise HTTPException(status_code=403, detail="Administrative writes are disabled")


@router.get("/prompts")
async def list_prompts(
    registry: Annotated[PromptRegistry, Depends(get_prompt_registry)],
    team_id: UUID | None = None,
) -> dict:
    return await registry.list_prompts(team_id)


@router.post("/prompts", status_code=201)
async def create_prompt(
    body: PromptBody,
    registry: Annotated[PromptRegistry, Depends(get_prompt_registry)],
) -> dict:
    _require_mutations()
    try:
        return await registry.create_prompt(
            team_id=body.team_id, name=body.name, slug=body.slug, description=body.description
        )
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/prompts/{prompt_id}/versions", status_code=201)
async def add_prompt_version(
    prompt_id: UUID,
    body: PromptVersionBody,
    registry: Annotated[PromptRegistry, Depends(get_prompt_registry)],
) -> dict:
    _require_mutations()
    return await registry.add_version(
        prompt_id=prompt_id,
        system_prompt=body.system_prompt,
        user_template=body.user_template,
        variables=body.variables,
    )


@router.post("/prompts/{prompt_id}/promote")
async def promote_prompt(
    prompt_id: UUID,
    body: PromoteBody,
    registry: Annotated[PromptRegistry, Depends(get_prompt_registry)],
) -> dict:
    _require_mutations()
    try:
        return await registry.promote(prompt_id, body.version_id)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/eval-datasets")
async def list_datasets(
    evals: Annotated[EvalControl, Depends(get_eval_control)],
    team_id: UUID | None = None,
) -> dict:
    return await evals.list_datasets(team_id)


@router.post("/eval-datasets", status_code=201)
async def create_dataset(
    body: DatasetBody,
    evals: Annotated[EvalControl, Depends(get_eval_control)],
) -> dict:
    _require_mutations()
    try:
        return await evals.create_dataset(
            team_id=body.team_id, name=body.name, description=body.description, cases=body.cases
        )
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/eval-runs")
async def list_runs(
    evals: Annotated[EvalControl, Depends(get_eval_control)],
    team_id: UUID | None = None,
) -> dict:
    return await evals.list_runs(team_id)


@router.post("/eval-runs", status_code=202)
async def start_run(
    body: EvalRunBody,
    evals: Annotated[EvalControl, Depends(get_eval_control)],
) -> dict:
    _require_mutations()
    try:
        return await evals.start_run(
            team_id=body.team_id,
            dataset_id=body.dataset_id,
            name=body.name,
            prompt_version_ids=body.prompt_version_ids,
            model_names=body.model_names,
        )
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/eval-runs/{run_id}")
async def get_run(
    run_id: UUID,
    evals: Annotated[EvalControl, Depends(get_eval_control)],
) -> dict:
    try:
        return await evals.get_run(run_id)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/teams/{team_id}/guardrails")
async def get_guardrails_route(
    team_id: UUID,
    session: SessionDep,
    guardrails: Annotated[Any, Depends(get_guardrails)],
) -> dict:
    del session
    policy = await guardrails.get_policy(team_id)
    return {
        "blocked_topics": list(policy.blocked_topics),
        "cache_enabled": policy.cache_enabled,
        "cache_ttl_seconds": policy.cache_ttl_seconds,
        "cache_similarity_threshold": policy.cache_similarity_threshold,
        "shadow_enabled": policy.shadow_enabled,
        "shadow_model": policy.shadow_model,
    }


@router.put("/teams/{team_id}/guardrails")
async def put_guardrails_route(
    team_id: UUID,
    body: GuardrailBody,
    guardrails: Annotated[Any, Depends(get_guardrails)],
) -> dict:
    _require_mutations()
    from application.tomato.ports import GuardrailPolicy

    current = await guardrails.get_policy(team_id)
    policy = GuardrailPolicy(
        pii_enabled=current.pii_enabled,
        phone=current.phone,
        email=current.email,
        aadhaar=current.aadhaar,
        pan=current.pan,
        blocked_topics_enabled=bool(body.blocked_topics),
        blocked_topics=tuple(body.blocked_topics),
        json_validation_enabled=True,
        repair_retry_enabled=True,
        cache_enabled=body.cache_enabled,
        cache_ttl_seconds=body.cache_ttl_seconds,
        cache_similarity_threshold=body.cache_similarity_threshold,
        shadow_enabled=body.shadow_enabled,
        shadow_model=body.shadow_model,
    )
    updated = await guardrails.upsert_policy(team_id, policy)
    return {
        "blocked_topics": list(updated.blocked_topics),
        "cache_enabled": updated.cache_enabled,
        "shadow_enabled": updated.shadow_enabled,
        "shadow_model": updated.shadow_model,
    }


@router.get("/shadow-report")
async def shadow_report(report: Annotated[Any, Depends(get_shadow_report)]) -> dict:
    return await report.report()

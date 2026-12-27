"""Tomato control-plane routes for teams, keys, traces, and usage."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from application.tomato.dashboard import TomatoDashboard
from application.tomato.teams import TeamManagement
from domain.tomato.errors import TomatoValidationError
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.tomato.runtime import tomato_settings
from api.wiring.tomato_dependencies import get_dashboard, get_team_management, provider_map

router = APIRouter(prefix="/tomato", tags=["tomato-control"])


class CreateTeamBody(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    slug: str | None = None
    description: str | None = None


class UpdateTeamBody(BaseModel):
    name: str | None = None
    status: str | None = None


class CreateKeyBody(BaseModel):
    name: str = Field(default="default", max_length=150)


class StatusBody(BaseModel):
    status: str


class RoutingBody(BaseModel):
    strategy: str


class LimitsBody(BaseModel):
    rpm: int | None = Field(default=None, gt=0)
    budget_inr: float | None = Field(default=None, ge=0)
    token_limit: int | None = Field(default=None, ge=0)


class ProviderLimitBody(BaseModel):
    provider: str = Field(min_length=1, max_length=50)
    model_name: str | None = Field(default=None, max_length=200)
    requests_per_minute: int | None = Field(default=None, gt=0)
    requests_per_day: int | None = Field(default=None, gt=0)
    tokens_per_minute: int | None = Field(default=None, gt=0)
    max_concurrent_requests: int | None = Field(default=None, gt=0)


def _require_mutations() -> None:
    if not tomato_settings().admin_mutations_enabled:
        raise HTTPException(status_code=403, detail="Administrative writes are disabled")


@router.get("/overview")
async def overview(dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)]) -> dict:
    return await dashboard.overview()


@router.get("/teams")
async def list_teams(teams: Annotated[TeamManagement, Depends(get_team_management)]) -> dict:
    return {"teams": await teams.list_teams()}


@router.post("/teams", status_code=201)
async def create_team(
    body: CreateTeamBody,
    teams: Annotated[TeamManagement, Depends(get_team_management)],
) -> dict:
    _require_mutations()
    try:
        return await teams.create_team(name=body.name, slug=body.slug, description=body.description)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/teams/{team_id}")
async def update_team(
    team_id: UUID,
    body: UpdateTeamBody,
    teams: Annotated[TeamManagement, Depends(get_team_management)],
) -> dict:
    _require_mutations()
    try:
        updated = await teams.update_team(team_id, name=body.name, status=body.status)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=404, detail="Team not found")
    return updated


@router.get("/teams/{team_id}/api-keys")
async def list_keys(
    team_id: UUID, teams: Annotated[TeamManagement, Depends(get_team_management)]
) -> dict:
    return {"api_keys": await teams.list_api_keys(team_id)}


@router.post("/teams/{team_id}/api-keys", status_code=201)
async def create_key(
    team_id: UUID,
    body: CreateKeyBody,
    teams: Annotated[TeamManagement, Depends(get_team_management)],
) -> dict:
    _require_mutations()
    try:
        return await teams.create_api_key(team_id, body.name)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/teams/{team_id}/api-keys/{key_id}/revoke")
async def revoke_key(
    team_id: UUID,
    key_id: UUID,
    teams: Annotated[TeamManagement, Depends(get_team_management)],
) -> dict:
    _require_mutations()
    revoked = await teams.revoke_api_key(team_id, key_id)
    if not revoked:
        raise HTTPException(status_code=404, detail="API key not found")
    return {"status": "revoked"}


@router.get("/teams/{team_id}/limits")
async def get_limits(
    team_id: UUID, dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)]
) -> dict:
    return await dashboard.limits(team_id)


@router.put("/teams/{team_id}/limits")
async def update_limits(
    team_id: UUID,
    body: LimitsBody,
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
) -> dict:
    _require_mutations()
    return await dashboard.update_limits(
        team_id, rpm=body.rpm, budget_inr=body.budget_inr, token_limit=body.token_limit
    )


@router.put("/teams/{team_id}/routing")
async def update_routing(
    team_id: UUID,
    body: RoutingBody,
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
) -> dict:
    _require_mutations()
    try:
        return await dashboard.set_routing(team_id, body.strategy)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/providers")
async def list_providers(dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)]) -> dict:
    return await dashboard.providers()


@router.patch("/providers/{slug}")
async def update_provider(
    slug: str,
    body: StatusBody,
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
) -> dict:
    _require_mutations()
    try:
        return await dashboard.set_provider_status(slug, body.status)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/providers/{slug}/test")
async def test_provider(slug: str) -> dict:
    settings = tomato_settings()
    provider = provider_map(settings).get(slug)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider is not configured")
    ok = await provider.ping(settings.provider_timeout_seconds)
    return {"slug": slug, "ok": ok}


@router.get("/models")
async def list_models(dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)]) -> dict:
    return await dashboard.models()


@router.get("/provider-limits")
async def list_provider_limits(
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
) -> dict:
    return await dashboard.provider_limits()


@router.put("/provider-limits")
async def update_provider_limits(
    body: ProviderLimitBody,
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
) -> dict:
    _require_mutations()
    try:
        return await dashboard.update_provider_limit(
            provider_slug=body.provider,
            model_name=body.model_name,
            requests_per_minute=body.requests_per_minute,
            requests_per_day=body.requests_per_day,
            tokens_per_minute=body.tokens_per_minute,
            max_concurrent_requests=body.max_concurrent_requests,
        )
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/models/{model_id}")
async def update_model(
    model_id: UUID,
    body: StatusBody,
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
) -> dict:
    _require_mutations()
    try:
        return await dashboard.set_model_status(model_id, body.status)
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/traces")
async def list_traces(
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
    request_id: str | None = Query(default=None, max_length=200),
    q: str | None = Query(default=None, max_length=150),
    team_id: UUID | None = None,
    provider: str | None = Query(default=None, max_length=50),
    status: str | None = Query(default=None, max_length=20),
    cache_hit: bool | None = None,
    fallback: bool | None = None,
    sort: str = Query(default="newest", max_length=32),
    limit: int | None = Query(default=None, ge=1, le=100),
) -> dict:
    try:
        return await dashboard.traces(
            request_id=request_id,
            search=q,
            team_id=team_id,
            provider=provider,
            status=status,
            cache_hit=cache_hit,
            fallback=fallback,
            sort=sort,
            limit=limit,
        )
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/usage")
async def list_usage(
    dashboard: Annotated[TomatoDashboard, Depends(get_dashboard)],
    q: str | None = Query(default=None, max_length=150),
    team_id: UUID | None = None,
    usage_source: str | None = Query(default=None, max_length=32),
    sort: str = Query(default="newest", max_length=32),
    limit: int | None = Query(default=None, ge=1, le=50),
) -> dict:
    try:
        return await dashboard.usage(
            search=q,
            team_id=team_id,
            usage_source=usage_source,
            sort=sort,
            limit=limit,
        )
    except TomatoValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

"""Tomato dashboard queries and operator mutations."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from domain.tomato.errors import TomatoValidationError

from application.tomato.list_query import (
    TRACE_LIST_MAX,
    TRACE_SORTS,
    TRACE_STATUSES,
    USAGE_LIST_MAX,
    USAGE_SORTS,
    USAGE_SOURCES,
    clamp_limit,
    clean_search,
    require_choice,
    require_sort,
)
from application.tomato.ports import DashboardRepository

_PROVIDER_STATUSES = {"active", "inactive", "disabled"}
_MODEL_STATUSES = {"active", "inactive", "disabled"}
_STRATEGIES = {"cheapest", "fastest", "best_quality"}


class TomatoDashboard:
    def __init__(self, dashboard: DashboardRepository) -> None:
        self._dashboard = dashboard

    async def overview(self) -> dict:
        overview = await self._dashboard.overview()
        return overview

    async def providers(self) -> dict:
        return {"providers": await self._dashboard.list_providers()}

    async def models(self) -> dict:
        return {"models": await self._dashboard.list_models()}

    async def provider_limits(self) -> dict:
        return {"provider_limits": await self._dashboard.list_provider_limits()}

    async def update_provider_limit(
        self,
        *,
        provider_slug: str,
        model_name: str | None,
        requests_per_minute: int | None,
        requests_per_day: int | None,
        tokens_per_minute: int | None,
        max_concurrent_requests: int | None,
    ) -> dict:
        updated = await self._dashboard.upsert_provider_limit(
            provider_slug=provider_slug,
            model_name=model_name,
            requests_per_minute=requests_per_minute,
            requests_per_day=requests_per_day,
            tokens_per_minute=tokens_per_minute,
            max_concurrent_requests=max_concurrent_requests,
        )
        if updated is None:
            raise TomatoValidationError("provider or model not found", code="not_found")
        return updated

    async def traces(
        self,
        *,
        request_id: str | None = None,
        search: str | None = None,
        team_id: UUID | None = None,
        provider: str | None = None,
        status: str | None = None,
        cache_hit: bool | None = None,
        fallback: bool | None = None,
        sort: str | None = None,
        limit: int | None = None,
    ) -> dict:
        cleaned_request_id = request_id.strip() if request_id else None
        if cleaned_request_id == "":
            cleaned_request_id = None
        if cleaned_request_id and len(cleaned_request_id) > 200:
            raise TomatoValidationError("request id is too long", code="invalid_request_id")
        cleaned_provider = provider.strip() if provider else None
        if cleaned_provider == "":
            cleaned_provider = None
        if cleaned_provider and len(cleaned_provider) > 50:
            raise TomatoValidationError("invalid provider", code="invalid_provider")
        return {
            "traces": await self._dashboard.list_traces(
                limit=clamp_limit(limit, default=TRACE_LIST_MAX, maximum=TRACE_LIST_MAX),
                request_id=cleaned_request_id,
                search=clean_search(search),
                team_id=team_id,
                provider=cleaned_provider,
                status=require_choice(status, TRACE_STATUSES, field="status"),
                cache_hit=cache_hit,
                fallback=fallback,
                sort=require_sort(sort, TRACE_SORTS, default="newest"),
            )
        }

    async def usage(
        self,
        *,
        search: str | None = None,
        team_id: UUID | None = None,
        usage_source: str | None = None,
        sort: str | None = None,
        limit: int | None = None,
    ) -> dict:
        return {
            "usage": await self._dashboard.list_usage(
                limit=clamp_limit(limit, default=USAGE_LIST_MAX, maximum=USAGE_LIST_MAX),
                search=clean_search(search),
                team_id=team_id,
                usage_source=require_choice(usage_source, USAGE_SOURCES, field="usage_source"),
                sort=require_sort(sort, USAGE_SORTS, default="newest"),
            )
        }

    async def spend_by_team(self, start: datetime, end: datetime) -> list[dict]:
        return await self._dashboard.spend_by_team_between(start, end)

    async def set_provider_status(self, slug: str, status: str) -> dict:
        if status not in _PROVIDER_STATUSES:
            raise TomatoValidationError("invalid provider status", code="invalid_status")
        updated = await self._dashboard.set_provider_status(slug, status)
        if not updated:
            raise TomatoValidationError("provider not found", code="provider_not_found")
        return {"slug": slug, "status": status}

    async def set_model_status(self, model_id: UUID, status: str) -> dict:
        if status not in _MODEL_STATUSES:
            raise TomatoValidationError("invalid model status", code="invalid_status")
        updated = await self._dashboard.set_model_status(model_id, status)
        if not updated:
            raise TomatoValidationError("model not found", code="model_not_found")
        return {"id": str(model_id), "status": status}

    async def set_routing(self, team_id: UUID, strategy: str) -> dict:
        if strategy not in _STRATEGIES:
            raise TomatoValidationError("invalid routing strategy", code="invalid_strategy")
        updated = await self._dashboard.set_team_routing_strategy(team_id, strategy)
        if updated is None:
            raise TomatoValidationError("team routing policy not found", code="policy_not_found")
        return updated

    async def update_limits(
        self,
        team_id: UUID,
        *,
        rpm: int | None,
        budget_inr: float | None,
        token_limit: int | None,
    ) -> dict:
        return await self._dashboard.upsert_team_limits(
            team_id,
            rpm=rpm,
            budget_inr=Decimal(str(budget_inr)) if budget_inr is not None else None,
            token_limit=token_limit,
        )

    async def limits(self, team_id: UUID) -> dict:
        return await self._dashboard.get_team_limits_view(team_id)

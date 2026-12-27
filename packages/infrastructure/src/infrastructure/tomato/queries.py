"""SQLAlchemy read/write helpers for Tomato dashboard, policies, and eval hooks."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from application.tomato.ports import TeamLimitPolicy
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.tomato_models import (
    BlockedTopic,
    ModelPricing,
    Provider,
    ProviderAttempt,
    ProviderModel,
    ProviderRateLimit,
    RequestTrace,
    RoutingPolicy,
    Team,
    TeamBudget,
    TeamGuardrail,
    TeamRateLimit,
    UsageRecord,
)
from infrastructure.tomato.catalogue_seed import RETIRED_MODEL_NAMES


def _like_contains(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class SqlAlchemyPolicyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_limits(self, team_id: UUID, api_key_id: UUID) -> TeamLimitPolicy:
        team_limit = await self._session.scalar(
            select(TeamRateLimit).where(
                TeamRateLimit.team_id == team_id,
                TeamRateLimit.api_key_id.is_(None),
            )
        )
        key_limit = await self._session.scalar(
            select(TeamRateLimit).where(TeamRateLimit.api_key_id == api_key_id)
        )
        budget = await self._session.scalar(
            select(TeamBudget)
            .where(TeamBudget.team_id == team_id, TeamBudget.status == "active")
            .order_by(TeamBudget.created_at.desc())
        )
        monthly = None
        token_limit = None
        enforcement = "hard"
        if budget is not None:
            token_limit = budget.token_limit
            enforcement = budget.enforcement_type
            if budget.budget_amount is not None:
                amount = Decimal(str(budget.budget_amount))
                monthly = amount if budget.currency == "INR" else amount * Decimal("83.0")
        return TeamLimitPolicy(
            team_rpm=team_limit.requests_per_minute if team_limit else None,
            key_rpm=key_limit.requests_per_minute if key_limit else None,
            monthly_budget_inr=monthly,
            token_limit=token_limit,
            enforcement_type=enforcement,
        )


class SqlAlchemyEvalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def apply_eval_limits(
        self,
        team_id: UUID,
        *,
        rpm: int | None,
        budget_inr: Decimal | None,
        blocked_topics: list[str] | None,
    ) -> None:
        if rpm:
            self._session.add(TeamRateLimit(id=uuid4(), team_id=team_id, requests_per_minute=rpm))
        if budget_inr is not None:
            self._session.add(
                TeamBudget(
                    id=uuid4(),
                    team_id=team_id,
                    budget_name="eval",
                    period_type="monthly",
                    budget_amount=budget_inr,
                    currency="INR",
                    start_date=date.today(),
                    enforcement_type="hard",
                    status="active",
                )
            )
        if blocked_topics:
            self._session.add(
                TeamGuardrail(
                    id=uuid4(),
                    team_id=team_id,
                    is_blocked_topics_enabled=True,
                    is_json_validation_enabled=True,
                    is_repair_retry_enabled=True,
                    configuration={"blocked_topics": blocked_topics},
                )
            )
            for topic in blocked_topics:
                self._session.add(
                    BlockedTopic(
                        id=uuid4(),
                        team_id=team_id,
                        topic=str(topic),
                        rule_type="keyword",
                        status="active",
                    )
                )
        await self._session.flush()

    async def list_active_provider_slugs(self) -> list[str]:
        rows = (
            await self._session.scalars(
                select(Provider.slug).where(Provider.status == "active").order_by(Provider.slug)
            )
        ).all()
        return list(rows)


class SqlAlchemyDashboardRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def overview(self) -> dict[str, Any]:
        request_count = int(await self._session.scalar(select(func.count()).select_from(RequestTrace)) or 0)
        error_count = int(
            await self._session.scalar(
                select(func.count()).select_from(RequestTrace).where(RequestTrace.request_status == "failed")
            )
            or 0
        )
        tokens = int(
            await self._session.scalar(select(func.coalesce(func.sum(UsageRecord.total_tokens), 0))) or 0
        )
        spend = await self._session.scalar(select(func.coalesce(func.sum(UsageRecord.total_cost_inr), 0)))
        latencies = (
            await self._session.scalars(
                select(RequestTrace.total_latency_ms)
                .where(RequestTrace.total_latency_ms.is_not(None))
                .order_by(RequestTrace.total_latency_ms.asc())
                .limit(2000)
            )
        ).all()
        values = [int(item) for item in latencies if item is not None]
        cache_hits = int(
            await self._session.scalar(
                select(func.count()).select_from(RequestTrace).where(RequestTrace.is_cache_hit.is_(True))
            )
            or 0
        )
        spend_rows = (
            await self._session.execute(
                select(
                    UsageRecord.team_id,
                    func.coalesce(func.sum(UsageRecord.total_cost_inr), 0),
                    func.coalesce(func.sum(UsageRecord.total_tokens), 0),
                ).group_by(UsageRecord.team_id)
            )
        ).all()
        teams = {row.id: row for row in (await self._session.scalars(select(Team))).all()}
        return {
            "request_count": request_count,
            "error_count": error_count,
            "success_count": max(request_count - error_count, 0),
            "total_tokens": tokens,
            "spend_inr": str(spend or 0),
            "error_rate": (error_count / request_count) if request_count else 0,
            "p50_latency_ms": _percentile(values, 50),
            "p95_latency_ms": _percentile(values, 95),
            "cache_hits": cache_hits,
            "cache_hit_rate": (cache_hits / request_count) if request_count else 0,
            "spend_by_team": [
                {
                    "team_id": str(team_id),
                    "team_name": teams[team_id].name if team_id in teams else str(team_id),
                    "spend_inr": str(amount or 0),
                    "total_tokens": int(token_total or 0),
                }
                for team_id, amount, token_total in spend_rows
            ],
        }

    async def list_providers(self) -> list[dict[str, Any]]:
        rows = (await self._session.scalars(select(Provider).order_by(Provider.slug))).all()
        return [
            {
                "id": str(row.id),
                "name": row.name,
                "slug": row.slug,
                "status": row.status,
                "credential_ref": row.credential_ref,
            }
            for row in rows
        ]

    async def list_models(self) -> list[dict[str, Any]]:
        rows = (
            await self._session.scalars(
                select(ProviderModel).where(ProviderModel.model_name.notin_(RETIRED_MODEL_NAMES))
            )
        ).all()
        if not rows:
            return []
        providers = {
            row.id: row
            for row in (await self._session.scalars(select(Provider))).all()
        }
        pricing_rows = (
            await self._session.scalars(
                select(ModelPricing).where(ModelPricing.effective_to.is_(None))
            )
        ).all()
        pricing_by_model = {row.model_id: row for row in pricing_rows}
        result: list[dict[str, Any]] = []
        for model in rows:
            provider = providers.get(model.provider_id)
            pricing = pricing_by_model.get(model.id)
            meta = model.record_metadata or {}
            result.append(
                {
                    "id": str(model.id),
                    "provider": provider.slug if provider else "",
                    "model_name": model.model_name,
                    "display_name": model.display_name,
                    "status": model.status,
                    "is_streaming_supported": model.is_streaming_supported,
                    "is_tools_supported": model.is_tools_supported,
                    "is_json_mode_supported": model.is_json_mode_supported,
                    "is_embeddings_supported": model.is_embeddings_supported,
                    "quality_rank": int(meta.get("quality_rank") or 50),
                    "latency_rank": int(meta.get("latency_rank") or 50),
                    "input_price_per_million": (
                        str(pricing.input_price_per_million) if pricing else None
                    ),
                    "output_price_per_million": (
                        str(pricing.output_price_per_million) if pricing else None
                    ),
                    "currency": pricing.currency if pricing else None,
                }
            )
        return result

    async def list_provider_limits(self) -> list[dict[str, Any]]:
        rows = (await self._session.scalars(select(ProviderRateLimit))).all()
        providers = {
            row.id: row
            for row in (await self._session.scalars(select(Provider))).all()
        }
        models = {
            row.id: row
            for row in (await self._session.scalars(select(ProviderModel))).all()
        }
        return [
            {
                "id": str(row.id),
                "provider": providers[row.provider_id].slug if row.provider_id in providers else "",
                "model_name": models[row.model_id].model_name if row.model_id in models else None,
                "requests_per_minute": row.requests_per_minute,
                "requests_per_day": row.requests_per_day,
                "tokens_per_minute": row.tokens_per_minute,
                "max_concurrent_requests": row.max_concurrent_requests,
                "configuration_source": row.configuration_source,
            }
            for row in rows
        ]

    async def upsert_provider_limit(
        self,
        *,
        provider_slug: str,
        model_name: str | None,
        requests_per_minute: int | None,
        requests_per_day: int | None,
        tokens_per_minute: int | None,
        max_concurrent_requests: int | None,
    ) -> dict[str, Any] | None:
        provider = await self._session.scalar(select(Provider).where(Provider.slug == provider_slug))
        if provider is None:
            return None
        model = None
        if model_name:
            model = await self._session.scalar(
                select(ProviderModel).where(
                    ProviderModel.provider_id == provider.id,
                    ProviderModel.model_name == model_name,
                )
            )
            if model is None:
                return None
        model_filter = (
            ProviderRateLimit.model_id == model.id
            if model is not None
            else ProviderRateLimit.model_id.is_(None)
        )
        existing = await self._session.scalar(
            select(ProviderRateLimit).where(
                ProviderRateLimit.provider_id == provider.id,
                model_filter,
            )
        )
        if existing is None:
            existing = ProviderRateLimit(
                id=uuid4(),
                provider_id=provider.id,
                model_id=model.id if model else None,
                configuration_source="manual",
            )
            self._session.add(existing)
        existing.requests_per_minute = requests_per_minute
        existing.requests_per_day = requests_per_day
        existing.tokens_per_minute = tokens_per_minute
        existing.max_concurrent_requests = max_concurrent_requests
        existing.configuration_source = "manual"
        await self._session.flush()
        return {
            "id": str(existing.id),
            "provider": provider.slug,
            "model_name": model.model_name if model else None,
            "requests_per_minute": existing.requests_per_minute,
            "requests_per_day": existing.requests_per_day,
            "tokens_per_minute": existing.tokens_per_minute,
            "max_concurrent_requests": existing.max_concurrent_requests,
            "configuration_source": existing.configuration_source,
        }

    async def list_traces(
        self,
        limit: int = 100,
        request_id: str | None = None,
        search: str | None = None,
        team_id: UUID | None = None,
        provider: str | None = None,
        status: str | None = None,
        cache_hit: bool | None = None,
        fallback: bool | None = None,
        sort: str = "newest",
    ) -> list[dict[str, Any]]:
        stmt = select(RequestTrace)
        usage_totals = None
        if sort in {"cost_desc", "tokens_desc"}:
            usage_totals = (
                select(
                    UsageRecord.trace_id.label("trace_id"),
                    func.coalesce(func.sum(UsageRecord.total_tokens), 0).label("tokens"),
                    func.coalesce(func.sum(UsageRecord.total_cost_inr), 0).label("cost"),
                )
                .group_by(UsageRecord.trace_id)
                .subquery()
            )
            stmt = stmt.outerjoin(usage_totals, usage_totals.c.trace_id == RequestTrace.id)
        if request_id:
            stmt = stmt.where(RequestTrace.request_id == request_id)
        if search:
            pattern = _like_contains(search)
            stmt = stmt.where(
                or_(
                    RequestTrace.request_id.ilike(pattern, escape="\\"),
                    RequestTrace.requested_model.ilike(pattern, escape="\\"),
                )
            )
        if team_id is not None:
            stmt = stmt.where(RequestTrace.team_id == team_id)
        if status:
            stmt = stmt.where(RequestTrace.request_status == status)
        if cache_hit is not None:
            stmt = stmt.where(RequestTrace.is_cache_hit.is_(cache_hit))
        if fallback is not None:
            stmt = stmt.where(RequestTrace.is_fallback_used.is_(fallback))
        if provider:
            attempt_match = exists(
                select(ProviderAttempt.id)
                .join(Provider, Provider.id == ProviderAttempt.provider_id)
                .where(
                    ProviderAttempt.trace_id == RequestTrace.id,
                    Provider.slug == provider,
                )
            )
            model_match = exists(
                select(ProviderModel.id)
                .join(Provider, Provider.id == ProviderModel.provider_id)
                .where(
                    ProviderModel.id == RequestTrace.selected_model_id,
                    Provider.slug == provider,
                )
            )
            stmt = stmt.where(or_(attempt_match, model_match))
        order = {
            "newest": RequestTrace.created_at.desc(),
            "oldest": RequestTrace.created_at.asc(),
            "latency_desc": RequestTrace.total_latency_ms.desc().nulls_last(),
            "latency_asc": RequestTrace.total_latency_ms.asc().nulls_last(),
            "cost_desc": (
                usage_totals.c.cost.desc().nulls_last()
                if usage_totals is not None
                else RequestTrace.created_at.desc()
            ),
            "tokens_desc": (
                usage_totals.c.tokens.desc().nulls_last()
                if usage_totals is not None
                else RequestTrace.created_at.desc()
            ),
        }.get(sort, RequestTrace.created_at.desc())
        stmt = stmt.order_by(order).limit(1 if request_id else limit)
        rows = (await self._session.scalars(stmt)).all()
        if not rows:
            return []
        trace_ids = [row.id for row in rows]
        attempts = (
            await self._session.scalars(
                select(ProviderAttempt).where(ProviderAttempt.trace_id.in_(trace_ids))
            )
        ).all()
        usage_rows = (
            await self._session.scalars(select(UsageRecord).where(UsageRecord.trace_id.in_(trace_ids)))
        ).all()
        providers = {row.id: row for row in (await self._session.scalars(select(Provider))).all()}
        models = {row.id: row for row in (await self._session.scalars(select(ProviderModel))).all()}
        usage_by_trace = {row.trace_id: row for row in usage_rows}
        success_attempt = {}
        for attempt in attempts:
            if attempt.status == "success":
                success_attempt[attempt.trace_id] = attempt
        result = []
        for row in rows:
            usage = usage_by_trace.get(row.id)
            attempt = success_attempt.get(row.id)
            model = models.get(row.selected_model_id) if row.selected_model_id else None
            provider = providers.get(attempt.provider_id) if attempt is not None else None
            if provider is None and model is not None:
                provider = providers.get(model.provider_id)
            result.append(
                {
                    "id": str(row.id),
                    "request_id": row.request_id,
                    "team_id": str(row.team_id),
                    "requested_model": row.requested_model,
                    "provider": provider.slug if provider is not None else None,
                    "model": model.model_name if model is not None else row.requested_model,
                    "status": row.request_status,
                    "latency_ms": row.total_latency_ms,
                    "fallback": row.is_fallback_used,
                    "cache_hit": row.is_cache_hit,
                    "streaming": row.is_streaming,
                    "tokens": usage.total_tokens if usage is not None else 0,
                    "cost_inr": str(usage.total_cost_inr or 0) if usage is not None else "0",
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
            )
        return result

    async def spend_by_team_between(self, start: datetime, end: datetime) -> list[dict[str, Any]]:
        spend_total = func.coalesce(func.sum(UsageRecord.total_cost_inr), 0)
        spend_rows = (
            await self._session.execute(
                select(
                    UsageRecord.team_id,
                    spend_total,
                    func.coalesce(func.sum(UsageRecord.total_tokens), 0),
                )
                .where(UsageRecord.created_at >= start, UsageRecord.created_at < end)
                .group_by(UsageRecord.team_id)
                .order_by(spend_total.desc())
                .limit(100)
            )
        ).all()
        team_ids = [team_id for team_id, _, _ in spend_rows]
        teams = {}
        if team_ids:
            teams = {
                row.id: row
                for row in (await self._session.scalars(select(Team).where(Team.id.in_(team_ids)))).all()
            }
        return [
            {
                "team_id": str(team_id),
                "team_name": teams[team_id].name if team_id in teams else str(team_id),
                "spend_inr": str(amount or 0),
                "total_tokens": int(token_total or 0),
            }
            for team_id, amount, token_total in spend_rows
        ]

    async def list_usage(
        self,
        limit: int = 50,
        search: str | None = None,
        team_id: UUID | None = None,
        usage_source: str | None = None,
        sort: str = "newest",
    ) -> list[dict[str, Any]]:
        stmt = select(UsageRecord, Team.name).join(Team, Team.id == UsageRecord.team_id)
        if search:
            pattern = _like_contains(search)
            stmt = stmt.where(
                or_(
                    Team.name.ilike(pattern, escape="\\"),
                    Team.slug.ilike(pattern, escape="\\"),
                )
            )
        if team_id is not None:
            stmt = stmt.where(UsageRecord.team_id == team_id)
        if usage_source:
            stmt = stmt.where(UsageRecord.usage_source == usage_source)
        order = {
            "newest": UsageRecord.created_at.desc(),
            "oldest": UsageRecord.created_at.asc(),
            "tokens_desc": UsageRecord.total_tokens.desc(),
            "tokens_asc": UsageRecord.total_tokens.asc(),
            "spend_desc": UsageRecord.total_cost_inr.desc(),
            "spend_asc": UsageRecord.total_cost_inr.asc(),
        }.get(sort, UsageRecord.created_at.desc())
        rows = (await self._session.execute(stmt.order_by(order).limit(limit))).all()
        return [
            {
                "id": str(row.id),
                "team_id": str(row.team_id),
                "team_name": team_name,
                "input_tokens": row.input_tokens,
                "output_tokens": row.output_tokens,
                "thinking_tokens": row.thinking_tokens,
                "visible_output_tokens": max(int(row.output_tokens) - int(row.thinking_tokens or 0), 0),
                "total_tokens": row.total_tokens,
                "total_cost_inr": str(row.total_cost_inr or 0),
                "usage_source": row.usage_source,
            }
            for row, team_name in rows
        ]

    async def set_provider_status(self, slug: str, status: str) -> bool:
        row = await self._session.scalar(select(Provider).where(Provider.slug == slug))
        if row is None:
            return False
        row.status = status
        await self._session.flush()
        return True

    async def set_model_status(self, model_id: UUID, status: str) -> bool:
        row = await self._session.get(ProviderModel, model_id)
        if row is None:
            return False
        row.status = status
        await self._session.flush()
        return True

    async def set_team_routing_strategy(self, team_id: UUID, strategy: str) -> dict[str, Any] | None:
        team = await self._session.get(Team, team_id)
        if team is None:
            return None
        policy = None
        if team.default_routing_policy_id:
            policy = await self._session.get(RoutingPolicy, team.default_routing_policy_id)
        if policy is None:
            policy = await self._session.scalar(
                select(RoutingPolicy).where(
                    RoutingPolicy.team_id == team_id,
                    RoutingPolicy.is_default.is_(True),
                )
            )
        if policy is None:
            return None
        policy.strategy = strategy
        await self._session.flush()
        return {"team_id": str(team_id), "strategy": policy.strategy, "policy_id": str(policy.id)}

    async def upsert_team_limits(
        self,
        team_id: UUID,
        *,
        rpm: int | None,
        budget_inr: Decimal | None,
        token_limit: int | None,
    ) -> dict[str, Any]:
        if rpm is not None:
            existing = await self._session.scalar(
                select(TeamRateLimit).where(
                    TeamRateLimit.team_id == team_id,
                    TeamRateLimit.api_key_id.is_(None),
                )
            )
            if existing is None:
                self._session.add(
                    TeamRateLimit(id=uuid4(), team_id=team_id, requests_per_minute=rpm)
                )
            else:
                existing.requests_per_minute = rpm
        if budget_inr is not None or token_limit is not None:
            budget = await self._session.scalar(
                select(TeamBudget).where(TeamBudget.team_id == team_id, TeamBudget.status == "active")
            )
            if budget is None:
                self._session.add(
                    TeamBudget(
                        id=uuid4(),
                        team_id=team_id,
                        budget_name="default",
                        period_type="monthly",
                        budget_amount=budget_inr,
                        token_limit=token_limit,
                        currency="INR",
                        start_date=date.today(),
                        enforcement_type="hard",
                        status="active",
                    )
                )
            else:
                if budget_inr is not None:
                    budget.budget_amount = budget_inr
                if token_limit is not None:
                    budget.token_limit = token_limit
        await self._session.flush()
        return await self.get_team_limits_view(team_id)

    async def get_team_limits_view(self, team_id: UUID) -> dict[str, Any]:
        limits = await SqlAlchemyPolicyRepository(self._session).get_limits(team_id, team_id)
        return {
            "team_id": str(team_id),
            "rpm": limits.team_rpm,
            "budget_inr": str(limits.monthly_budget_inr) if limits.monthly_budget_inr is not None else None,
            "token_limit": limits.token_limit,
        }


def _percentile(sorted_values: list[int], percentile: int) -> int | None:
    if not sorted_values:
        return None
    index = min(len(sorted_values) - 1, max(0, int(round((percentile / 100) * (len(sorted_values) - 1)))))
    return sorted_values[index]

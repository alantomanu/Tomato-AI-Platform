"""SQLAlchemy repositories for Tomato teams, keys, and catalogue."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from application.tomato.ports import (
    ApiKeyRecord,
    CatalogueModel,
    ProviderQuota,
    RoutingPolicyRecord,
    TeamRecord,
)
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.tomato_models import (
    ApiKey,
    EvalResult,
    ModelPricing,
    Provider,
    ProviderAttempt,
    ProviderModel,
    ProviderRateLimit,
    ProviderResilienceConfig,
    RequestTrace,
    RoutingPolicy,
    RoutingPolicyModel,
    SemanticCacheEntry,
    Team,
    UsageRecord,
)
from infrastructure.tomato.catalogue_seed import (
    GENERIC_DISPLAY_NAMES,
    LEGACY_DEFAULT_PRICES,
    LEGACY_DEFAULT_RANKS,
    RETIRED_MODEL_NAMES,
    SEEDED_CATALOGUE,
    SeededCatalogueModel,
)

_DEFAULT_PRICING = {
    "gemini": (Decimal("0.10"), Decimal("0.40"), 80, 40),
    "groq": (Decimal("0.05"), Decimal("0.08"), 70, 10),
}


class SqlAlchemyTeamRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_team(self, *, name: str, slug: str, description: str | None) -> TeamRecord:
        row = Team(id=uuid4(), name=name, slug=slug, description=description, status="active")
        self._session.add(row)
        await self._session.flush()
        return _team(row)

    async def list_teams(self, limit: int = 100) -> list[TeamRecord]:
        bounded = min(max(limit, 1), 100)
        rows = (
            await self._session.scalars(
                select(Team).order_by(Team.created_at.desc()).limit(bounded)
            )
        ).all()
        return [_team(row) for row in rows]

    async def get_team(self, team_id: UUID) -> TeamRecord | None:
        row = await self._session.get(Team, team_id)
        return None if row is None else _team(row)

    async def update_team(
        self, team_id: UUID, *, name: str | None, status: str | None
    ) -> TeamRecord | None:
        row = await self._session.get(Team, team_id)
        if row is None:
            return None
        if name:
            row.name = name
        if status:
            row.status = status
        await self._session.flush()
        return _team(row)


class SqlAlchemyApiKeyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_key(
        self, *, team_id: UUID, name: str, key_prefix: str, key_hash: str
    ) -> ApiKeyRecord:
        row = ApiKey(
            id=uuid4(),
            team_id=team_id,
            name=name,
            key_prefix=key_prefix,
            key_hash=key_hash,
            status="active",
        )
        self._session.add(row)
        await self._session.flush()
        team = await self._session.get(Team, team_id)
        return _key(row, team.status if team else "disabled")

    async def get_by_hash(self, key_hash: str) -> ApiKeyRecord | None:
        row = await self._session.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash))
        if row is None:
            return None
        team = await self._session.get(Team, row.team_id)
        return _key(row, team.status if team else "disabled")

    async def list_for_team(self, team_id: UUID) -> list[ApiKeyRecord]:
        rows = (
            await self._session.scalars(select(ApiKey).where(ApiKey.team_id == team_id))
        ).all()
        team = await self._session.get(Team, team_id)
        status = team.status if team else "disabled"
        return [_key(row, status) for row in rows]

    async def revoke(self, team_id: UUID, key_id: UUID) -> bool:
        row = await self._session.get(ApiKey, key_id)
        if row is None or row.team_id != team_id:
            return False
        row.status = "revoked"
        row.revoked_at = datetime.now(UTC)
        await self._session.flush()
        return True


class SqlAlchemyCatalogueRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_models(self) -> list[CatalogueModel]:
        models = (
            await self._session.scalars(
                select(ProviderModel).where(ProviderModel.model_name.notin_(RETIRED_MODEL_NAMES))
            )
        ).all()
        return await self._map_models(models)

    async def get_model_by_name(self, model_name: str) -> CatalogueModel | None:
        if model_name in RETIRED_MODEL_NAMES:
            return None
        models = (
            await self._session.scalars(
                select(ProviderModel).where(ProviderModel.model_name == model_name)
            )
        ).all()
        if not models:
            return None
        active = [model for model in models if model.status == "active"]
        mapped = await self._map_models(active or list(models))
        return mapped[0] if mapped else None

    async def get_default_policy(self, team_id: UUID) -> RoutingPolicyRecord | None:
        team = await self._session.get(Team, team_id)
        policy = None
        if team and team.default_routing_policy_id:
            policy = await self._session.get(RoutingPolicy, team.default_routing_policy_id)
        if policy is None:
            policy = await self._session.scalar(
                select(RoutingPolicy).where(
                    RoutingPolicy.team_id == team_id,
                    RoutingPolicy.is_default.is_(True),
                    RoutingPolicy.status == "active",
                )
            )
        if policy is None:
            return None
        links = (
            await self._session.scalars(
                select(RoutingPolicyModel)
                .where(
                    RoutingPolicyModel.routing_policy_id == policy.id,
                    RoutingPolicyModel.is_enabled.is_(True),
                )
                .order_by(RoutingPolicyModel.priority.asc())
            )
        ).all()
        return RoutingPolicyRecord(
            id=policy.id,
            team_id=policy.team_id,
            strategy=policy.strategy,
            model_ids_in_priority=[link.model_id for link in links],
        )

    async def ensure_default_catalogue(self, *, gemini_model: str, groq_model: str) -> None:
        if gemini_model not in RETIRED_MODEL_NAMES:
            await self._ensure_provider_model("gemini", "Google Gemini", gemini_model, "Gemini chat")
        if groq_model not in RETIRED_MODEL_NAMES:
            await self._ensure_provider_model("groq", "Groq", groq_model, "Groq chat")
        await self._retire_obsolete_models()
        await self._seed_agreed_catalogue()
        active_models = (
            await self._session.scalars(
                select(ProviderModel).where(ProviderModel.status == "active")
            )
        ).all()
        chat_models = [model for model in active_models if not model.is_embeddings_supported]
        await self._attach_models_to_active_policies(chat_models)
        await self._detach_embedding_models_from_policies()

    async def ensure_team_routing(self, team_id: UUID, strategy: str) -> RoutingPolicyRecord:
        existing = await self.get_default_policy(team_id)
        if existing is not None:
            return existing
        policy = RoutingPolicy(
            id=uuid4(),
            team_id=team_id,
            name="default",
            strategy=strategy,
            is_default=True,
            status="active",
        )
        self._session.add(policy)
        await self._session.flush()
        models = [
            model
            for model in await self.list_models()
            if model.model_status == "active"
            and model.provider_status == "active"
            and not model.is_embeddings_supported
        ]
        for index, model in enumerate(models, start=1):
            self._session.add(
                RoutingPolicyModel(
                    id=uuid4(),
                    routing_policy_id=policy.id,
                    model_id=model.model_id,
                    priority=index,
                    is_enabled=True,
                )
            )
        team = await self._session.get(Team, team_id)
        if team is not None:
            team.default_routing_policy_id = policy.id
        await self._session.flush()
        return RoutingPolicyRecord(
            id=policy.id,
            team_id=team_id,
            strategy=strategy,
            model_ids_in_priority=[model.model_id for model in models],
        )

    async def _ensure_provider_model(
        self, slug: str, name: str, model_name: str, display_name: str
    ) -> ProviderModel | None:
        provider = await self._session.scalar(select(Provider).where(Provider.slug == slug))
        if provider is None:
            return None
        model = await self._session.scalar(
            select(ProviderModel).where(
                ProviderModel.provider_id == provider.id,
                ProviderModel.model_name == model_name,
            )
        )
        prices = _DEFAULT_PRICING[slug]
        if model is None:
            model = ProviderModel(
                id=uuid4(),
                provider_id=provider.id,
                model_name=model_name,
                display_name=display_name,
                is_streaming_supported=True,
                is_tools_supported=True,
                is_json_mode_supported=True,
                status="active",
                record_metadata={"quality_rank": prices[2], "latency_rank": prices[3]},
            )
            self._session.add(model)
            await self._session.flush()
        elif model.status != "active":
            model.status = "active"
            await self._session.flush()
        pricing = await self._session.scalar(
            select(ModelPricing).where(
                ModelPricing.model_id == model.id,
                ModelPricing.effective_to.is_(None),
            )
        )
        if pricing is None:
            self._session.add(
                ModelPricing(
                    id=uuid4(),
                    model_id=model.id,
                    input_price_per_million=prices[0],
                    output_price_per_million=prices[1],
                    currency="USD",
                    effective_from=datetime.now(UTC),
                )
            )
            await self._session.flush()
        return model

    async def _retire_obsolete_models(self) -> None:
        models = (
            await self._session.scalars(
                select(ProviderModel).where(ProviderModel.model_name.in_(RETIRED_MODEL_NAMES))
            )
        ).all()
        for model in models:
            await self._retire_catalogue_model(model)

    async def _retire_catalogue_model(self, model: ProviderModel) -> None:
        await self._session.execute(
            delete(RoutingPolicyModel).where(RoutingPolicyModel.model_id == model.id)
        )
        await self._session.execute(
            delete(ProviderRateLimit).where(ProviderRateLimit.model_id == model.id)
        )
        if await self._retired_model_has_history(model.id):
            model.status = "disabled"
            await self._session.flush()
            return
        await self._session.execute(
            delete(ProviderAttempt).where(ProviderAttempt.model_id == model.id)
        )
        await self._session.execute(delete(ModelPricing).where(ModelPricing.model_id == model.id))
        await self._session.delete(model)
        await self._session.flush()

    async def _retired_model_has_history(self, model_id: UUID) -> bool:
        checks = (
            select(UsageRecord.id).where(UsageRecord.model_id == model_id).limit(1),
            select(EvalResult.id).where(EvalResult.model_id == model_id).limit(1),
            select(RequestTrace.id).where(RequestTrace.selected_model_id == model_id).limit(1),
            select(SemanticCacheEntry.id)
            .where(SemanticCacheEntry.provider_model_id == model_id)
            .limit(1),
            select(ProviderResilienceConfig.id)
            .where(ProviderResilienceConfig.model_id == model_id)
            .limit(1),
        )
        for stmt in checks:
            if await self._session.scalar(stmt) is not None:
                return True
        return False

    async def _seed_agreed_catalogue(self) -> None:
        for spec in SEEDED_CATALOGUE:
            await self._ensure_seeded_model(spec)

    async def _ensure_seeded_model(self, spec: SeededCatalogueModel) -> None:
        provider = await self._session.scalar(
            select(Provider).where(Provider.slug == spec.provider_slug)
        )
        if provider is None:
            return
        model = await self._session.scalar(
            select(ProviderModel).where(
                ProviderModel.provider_id == provider.id,
                ProviderModel.model_name == spec.model_name,
            )
        )
        if model is None:
            model = ProviderModel(
                id=uuid4(),
                provider_id=provider.id,
                model_name=spec.model_name,
                display_name=spec.display_name,
                is_streaming_supported=spec.is_streaming_supported,
                is_tools_supported=spec.is_tools_supported,
                is_json_mode_supported=spec.is_json_mode_supported,
                is_embeddings_supported=spec.is_embeddings_supported,
                status="active",
                record_metadata={
                    "quality_rank": spec.quality_rank,
                    "latency_rank": spec.latency_rank,
                },
            )
            self._session.add(model)
            await self._session.flush()
        else:
            self._apply_seed_flags(model, spec)
            await self._session.flush()
        await self._ensure_seed_pricing(model, spec)
        await self._ensure_seed_limit(provider.id, model.id, spec)

    def _apply_seed_flags(self, model: ProviderModel, spec: SeededCatalogueModel) -> None:
        model.is_embeddings_supported = spec.is_embeddings_supported
        if spec.is_embeddings_supported:
            model.is_streaming_supported = False
            model.is_tools_supported = False
            model.is_json_mode_supported = False
        if model.display_name in GENERIC_DISPLAY_NAMES:
            model.display_name = spec.display_name
        meta = dict(model.record_metadata or {})
        legacy_ranks = LEGACY_DEFAULT_RANKS[spec.provider_slug]
        current_ranks = (int(meta.get("quality_rank") or 0), int(meta.get("latency_rank") or 0))
        if not meta.get("quality_rank") or current_ranks == legacy_ranks:
            meta["quality_rank"] = spec.quality_rank
            meta["latency_rank"] = spec.latency_rank
            model.record_metadata = meta

    async def _ensure_seed_pricing(
        self, model: ProviderModel, spec: SeededCatalogueModel
    ) -> None:
        pricing = await self._session.scalar(
            select(ModelPricing).where(
                ModelPricing.model_id == model.id,
                ModelPricing.effective_to.is_(None),
            )
        )
        if pricing is None:
            self._session.add(
                ModelPricing(
                    id=uuid4(),
                    model_id=model.id,
                    input_price_per_million=spec.input_price_per_million,
                    output_price_per_million=spec.output_price_per_million,
                    currency="USD",
                    effective_from=datetime.now(UTC),
                )
            )
            await self._session.flush()
            return
        legacy = LEGACY_DEFAULT_PRICES[spec.provider_slug]
        if (
            pricing.input_price_per_million,
            pricing.output_price_per_million,
        ) == legacy:
            pricing.input_price_per_million = spec.input_price_per_million
            pricing.output_price_per_million = spec.output_price_per_million
            await self._session.flush()

    async def _ensure_seed_limit(
        self, provider_id: UUID, model_id: UUID, spec: SeededCatalogueModel
    ) -> None:
        existing = await self._session.scalar(
            select(ProviderRateLimit).where(
                ProviderRateLimit.provider_id == provider_id,
                ProviderRateLimit.model_id == model_id,
            )
        )
        if existing is not None:
            return
        self._session.add(
            ProviderRateLimit(
                id=uuid4(),
                provider_id=provider_id,
                model_id=model_id,
                requests_per_minute=spec.requests_per_minute,
                requests_per_day=spec.requests_per_day,
                tokens_per_minute=spec.tokens_per_minute,
                max_concurrent_requests=None,
                configuration_source="manual",
            )
        )
        await self._session.flush()

    async def _detach_embedding_models_from_policies(self) -> None:
        embedding_ids = (
            await self._session.scalars(
                select(ProviderModel.id).where(ProviderModel.is_embeddings_supported.is_(True))
            )
        ).all()
        if not embedding_ids:
            return
        links = (
            await self._session.scalars(
                select(RoutingPolicyModel).where(
                    RoutingPolicyModel.model_id.in_(embedding_ids),
                    RoutingPolicyModel.is_enabled.is_(True),
                )
            )
        ).all()
        for link in links:
            link.is_enabled = False
        if links:
            await self._session.flush()

    async def _attach_models_to_active_policies(self, models: list[ProviderModel | None]) -> None:
        model_ids = [model.id for model in models if model is not None]
        if not model_ids:
            return
        policies = (
            await self._session.scalars(
                select(RoutingPolicy).where(RoutingPolicy.status == "active")
            )
        ).all()
        for policy in policies:
            links = (
                await self._session.scalars(
                    select(RoutingPolicyModel).where(
                        RoutingPolicyModel.routing_policy_id == policy.id
                    )
                )
            ).all()
            existing = {link.model_id for link in links}
            next_priority = max((link.priority for link in links), default=0)
            for model_id in model_ids:
                if model_id in existing:
                    continue
                next_priority += 1
                self._session.add(
                    RoutingPolicyModel(
                        id=uuid4(),
                        routing_policy_id=policy.id,
                        model_id=model_id,
                        priority=next_priority,
                        is_enabled=True,
                    )
                )
        await self._session.flush()

    async def _map_models(self, models: list[ProviderModel] | tuple[ProviderModel, ...]) -> list[CatalogueModel]:
        if not models:
            return []
        provider_ids = {model.provider_id for model in models}
        providers = {
            row.id: row
            for row in (
                await self._session.scalars(select(Provider).where(Provider.id.in_(provider_ids)))
            ).all()
        }
        model_ids = [model.id for model in models]
        pricing_rows = (
            await self._session.scalars(
                select(ModelPricing)
                .where(ModelPricing.model_id.in_(model_ids), ModelPricing.effective_to.is_(None))
                .order_by(ModelPricing.effective_from.desc())
            )
        ).all()
        pricing_by_model: dict = {}
        for row in pricing_rows:
            pricing_by_model.setdefault(row.model_id, row)
        mapped: list[CatalogueModel] = []
        for model in models:
            item = self._to_catalogue_model(model, providers.get(model.provider_id), pricing_by_model.get(model.id))
            if item is not None:
                mapped.append(item)
        return mapped

    def _to_catalogue_model(
        self,
        model: ProviderModel,
        provider: Provider | None,
        pricing: ModelPricing | None,
    ) -> CatalogueModel | None:
        if provider is None:
            return None
        meta = model.record_metadata or {}
        return CatalogueModel(
            model_id=model.id,
            provider_id=provider.id,
            provider_slug=provider.slug,
            model_name=model.model_name,
            display_name=model.display_name,
            is_streaming_supported=model.is_streaming_supported,
            is_tools_supported=model.is_tools_supported,
            provider_status=provider.status,
            model_status=model.status,
            quality_rank=int(meta.get("quality_rank") or 50),
            latency_rank=int(meta.get("latency_rank") or 50),
            input_price_per_million=pricing.input_price_per_million if pricing else Decimal("0"),
            output_price_per_million=pricing.output_price_per_million if pricing else Decimal("0"),
            pricing_id=pricing.id if pricing else None,
            currency=pricing.currency if pricing else "USD",
            is_json_mode_supported=model.is_json_mode_supported,
            has_pricing=pricing is not None,
            is_embeddings_supported=model.is_embeddings_supported,
        )


class SqlAlchemyProviderQuotaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_applicable(self, *, provider_id: UUID, model_id: UUID) -> list[ProviderQuota]:
        rows = (
            await self._session.scalars(
                select(ProviderRateLimit).where(ProviderRateLimit.provider_id == provider_id)
            )
        ).all()
        provider = await self._session.get(Provider, provider_id)
        model = await self._session.get(ProviderModel, model_id)
        if provider is None:
            return []
        applicable: list[ProviderQuota] = []
        for row in rows:
            if row.model_id is not None and row.model_id != model_id:
                continue
            applicable.append(
                ProviderQuota(
                    provider_id=provider.id,
                    provider_slug=provider.slug,
                    model_id=row.model_id,
                    model_name=model.model_name if row.model_id and model else None,
                    requests_per_minute=row.requests_per_minute,
                    requests_per_day=row.requests_per_day,
                    tokens_per_minute=row.tokens_per_minute,
                    max_concurrent_requests=row.max_concurrent_requests,
                )
            )
        return applicable


def _team(row: Team) -> TeamRecord:
    return TeamRecord(
        id=row.id,
        name=row.name,
        slug=row.slug,
        status=row.status,
        default_routing_policy_id=row.default_routing_policy_id,
        description=row.description,
    )


def _key(row: ApiKey, team_status: str) -> ApiKeyRecord:
    return ApiKeyRecord(
        id=row.id,
        team_id=row.team_id,
        name=row.name,
        key_prefix=row.key_prefix,
        key_hash=row.key_hash,
        status=row.status,
        team_status=team_status,
    )

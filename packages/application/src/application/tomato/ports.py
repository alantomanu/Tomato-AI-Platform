"""Tomato application ports. Implementations live in infrastructure."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID


@dataclass(frozen=True)
class TeamRecord:
    id: UUID
    name: str
    slug: str
    status: str
    default_routing_policy_id: UUID | None
    description: str | None = None


@dataclass(frozen=True)
class ApiKeyRecord:
    id: UUID
    team_id: UUID
    name: str
    key_prefix: str
    key_hash: str
    status: str
    team_status: str


@dataclass(frozen=True)
class CatalogueModel:
    model_id: UUID
    provider_id: UUID
    provider_slug: str
    model_name: str
    display_name: str
    is_streaming_supported: bool
    is_tools_supported: bool
    provider_status: str
    model_status: str
    quality_rank: int
    latency_rank: int
    input_price_per_million: Decimal
    output_price_per_million: Decimal
    pricing_id: UUID | None
    currency: str
    is_json_mode_supported: bool = True
    has_pricing: bool = True


@dataclass(frozen=True)
class ProviderQuota:
    provider_id: UUID
    provider_slug: str
    model_id: UUID | None
    model_name: str | None
    requests_per_minute: int | None
    requests_per_day: int | None
    tokens_per_minute: int | None
    max_concurrent_requests: int | None


@dataclass(frozen=True)
class RoutingPolicyRecord:
    id: UUID
    team_id: UUID
    strategy: str
    model_ids_in_priority: list[UUID]


@dataclass
class ProviderChatResult:
    content: str | None
    finish_reason: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    raw_model: str | None = None


@dataclass
class ProviderError(Exception):
    category: str
    message: str
    http_status: int | None = None
    retryable: bool = False


class TeamRepository(Protocol):
    async def create_team(self, *, name: str, slug: str, description: str | None) -> TeamRecord: ...
    async def list_teams(self) -> list[TeamRecord]: ...
    async def get_team(self, team_id: UUID) -> TeamRecord | None: ...
    async def update_team(
        self, team_id: UUID, *, name: str | None, status: str | None
    ) -> TeamRecord | None: ...


class ApiKeyRepository(Protocol):
    async def create_key(
        self, *, team_id: UUID, name: str, key_prefix: str, key_hash: str
    ) -> ApiKeyRecord: ...
    async def get_by_hash(self, key_hash: str) -> ApiKeyRecord | None: ...
    async def list_for_team(self, team_id: UUID) -> list[ApiKeyRecord]: ...
    async def revoke(self, team_id: UUID, key_id: UUID) -> bool: ...


class CatalogueRepository(Protocol):
    async def list_models(self) -> list[CatalogueModel]: ...
    async def get_model_by_name(self, model_name: str) -> CatalogueModel | None: ...
    async def get_default_policy(self, team_id: UUID) -> RoutingPolicyRecord | None: ...
    async def ensure_default_catalogue(
        self,
        *,
        gemini_model: str,
        groq_model: str,
    ) -> None: ...
    async def ensure_team_routing(self, team_id: UUID, strategy: str) -> RoutingPolicyRecord: ...


class LimitStore(Protocol):
    async def hit_rpm(self, key: str, limit: int, window_seconds: int = 60) -> bool: ...
    async def reserve_budget(
        self, team_id: str, estimated_inr: Decimal, monthly_limit: Decimal | None
    ) -> bool: ...
    async def release_budget(self, team_id: str, estimated_inr: Decimal) -> None: ...
    async def add_spend(self, team_id: str, amount_inr: Decimal) -> None: ...
    async def add_tokens(self, team_id: str, tokens: int) -> None: ...
    async def current_tokens(self, team_id: str) -> int: ...


class ProviderQuotaRepository(Protocol):
    async def list_applicable(
        self, *, provider_id: UUID, model_id: UUID
    ) -> list[ProviderQuota]: ...


class ProviderQuotaStore(Protocol):
    async def try_acquire(
        self,
        *,
        scope: str,
        requests_per_minute: int | None,
        requests_per_day: int | None,
        tokens_per_minute: int | None,
        max_concurrent_requests: int | None,
    ) -> bool: ...
    async def release_concurrency(
        self, *, scope: str, max_concurrent_requests: int | None
    ) -> None: ...
    async def add_tokens(self, *, scope: str, tokens: int, tokens_per_minute: int | None) -> None: ...


class CircuitStore(Protocol):
    async def allow(self, provider_slug: str) -> bool: ...
    async def record_success(self, provider_slug: str) -> None: ...
    async def record_failure(self, provider_slug: str) -> None: ...


class TraceQueue(Protocol):
    async def publish(self, event: dict[str, Any], timeout_seconds: float) -> bool: ...


class ChatProvider(Protocol):
    slug: str

    async def complete(self, *, model: str, request: dict[str, Any], timeout_seconds: float) -> ProviderChatResult: ...

    def stream(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> AsyncIterator[dict[str, Any]]: ...

    async def ping(self, timeout_seconds: float) -> bool: ...


class TracePersistence(Protocol):
    async def persist_completed_request(self, payload: dict[str, Any]) -> None: ...


@dataclass(frozen=True)
class UsageSnapshot:
    input_tokens: int
    output_tokens: int
    total_tokens: int
    usage_source: str
    input_cost: Decimal
    output_cost: Decimal
    total_cost: Decimal
    currency: str
    total_cost_inr: Decimal
    pricing_id: UUID | None
    recorded_at: datetime


@dataclass(frozen=True)
class TeamLimitPolicy:
    team_rpm: int | None
    key_rpm: int | None
    monthly_budget_inr: Decimal | None
    token_limit: int | None
    enforcement_type: str


class PolicyRepository(Protocol):
    async def get_limits(self, team_id: UUID, api_key_id: UUID) -> TeamLimitPolicy: ...


class DashboardRepository(Protocol):
    async def overview(self) -> dict[str, Any]: ...
    async def list_providers(self) -> list[dict[str, Any]]: ...
    async def list_models(self) -> list[dict[str, Any]]: ...
    async def list_provider_limits(self) -> list[dict[str, Any]]: ...
    async def upsert_provider_limit(
        self,
        *,
        provider_slug: str,
        model_name: str | None,
        requests_per_minute: int | None,
        requests_per_day: int | None,
        tokens_per_minute: int | None,
        max_concurrent_requests: int | None,
    ) -> dict[str, Any] | None: ...
    async def list_traces(self, limit: int = 50) -> list[dict[str, Any]]: ...
    async def list_usage(self, limit: int = 50) -> list[dict[str, Any]]: ...
    async def set_provider_status(self, slug: str, status: str) -> bool: ...
    async def set_model_status(self, model_id: UUID, status: str) -> bool: ...
    async def set_team_routing_strategy(self, team_id: UUID, strategy: str) -> dict[str, Any] | None: ...
    async def upsert_team_limits(
        self,
        team_id: UUID,
        *,
        rpm: int | None,
        budget_inr: Decimal | None,
        token_limit: int | None,
    ) -> dict[str, Any]: ...
    async def get_team_limits_view(self, team_id: UUID) -> dict[str, Any]: ...


class EvalRepository(Protocol):
    async def apply_eval_limits(
        self,
        team_id: UUID,
        *,
        rpm: int | None,
        budget_inr: Decimal | None,
        blocked_topics: list[str] | None,
    ) -> None: ...
    async def list_active_provider_slugs(self) -> list[str]: ...

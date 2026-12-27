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
    is_embeddings_supported: bool = False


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
    thinking_tokens: int | None = None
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
    ) -> list[dict[str, Any]]: ...
    async def list_usage(
        self,
        limit: int = 50,
        search: str | None = None,
        team_id: UUID | None = None,
        usage_source: str | None = None,
        sort: str = "newest",
    ) -> list[dict[str, Any]]: ...
    async def spend_by_team_between(self, start: datetime, end: datetime) -> list[dict[str, Any]]: ...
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


@dataclass(frozen=True)
class GuardrailPolicy:
    pii_enabled: bool = True
    phone: bool = True
    email: bool = True
    aadhaar: bool = True
    pan: bool = True
    blocked_topics_enabled: bool = False
    blocked_topics: tuple[str, ...] = ()
    json_validation_enabled: bool = True
    repair_retry_enabled: bool = True
    cache_enabled: bool = True
    cache_ttl_seconds: int = 300
    cache_similarity_threshold: float = 0.92
    shadow_enabled: bool = False
    shadow_model: str | None = None


@dataclass(frozen=True)
class CachedCompletion:
    response_payload: dict[str, Any]
    similarity: float
    cache_id: UUID


@dataclass(frozen=True)
class ResolvedPrompt:
    prompt_id: UUID
    version_id: UUID
    slug: str
    version_number: int
    system_prompt: str | None
    user_template: str | None


class GuardrailRepository(Protocol):
    async def get_policy(self, team_id: UUID) -> GuardrailPolicy: ...
    async def upsert_policy(self, team_id: UUID, policy: GuardrailPolicy) -> GuardrailPolicy: ...


class EmbeddingClient(Protocol):
    async def embed(self, text: str, timeout_seconds: float) -> list[float]: ...


class SemanticCacheStore(Protocol):
    async def lookup(
        self,
        *,
        team_id: UUID,
        cache_key: str,
        embedding: list[float],
        threshold: float,
        prompt_version_id: UUID | None,
        requested_model: str,
        response_format_digest: str,
    ) -> CachedCompletion | None: ...
    async def store(
        self,
        *,
        team_id: UUID,
        cache_key: str,
        request_text: str,
        embedding: list[float],
        response_payload: dict[str, Any],
        threshold: float,
        ttl_seconds: int,
        provider_model_id: UUID | None,
        prompt_version_id: UUID | None,
        requested_model: str,
        response_format_digest: str,
    ) -> None: ...
    async def hit_rate(self) -> dict[str, Any]: ...


class PromptRepository(Protocol):
    async def resolve_active(self, team_id: UUID, slug: str) -> ResolvedPrompt | None: ...
    async def list_prompts(self, team_id: UUID | None = None) -> list[dict[str, Any]]: ...
    async def create_prompt(
        self, *, team_id: UUID, name: str, slug: str, description: str | None
    ) -> dict[str, Any]: ...
    async def add_version(
        self,
        *,
        prompt_id: UUID,
        system_prompt: str | None,
        user_template: str | None,
        variables: dict[str, Any],
    ) -> dict[str, Any]: ...
    async def promote_version(self, prompt_id: UUID, version_id: UUID) -> dict[str, Any]: ...


class EvalJobRepository(Protocol):
    async def create_dataset(
        self, *, team_id: UUID, name: str, description: str | None, cases: list[dict[str, Any]]
    ) -> dict[str, Any]: ...
    async def list_datasets(self, team_id: UUID | None = None) -> list[dict[str, Any]]: ...
    async def create_run(
        self,
        *,
        team_id: UUID,
        dataset_id: UUID,
        name: str,
        configuration: dict[str, Any],
    ) -> dict[str, Any]: ...
    async def get_run(self, run_id: UUID) -> dict[str, Any] | None: ...
    async def list_runs(self, team_id: UUID | None = None) -> list[dict[str, Any]]: ...
    async def mark_run(self, run_id: UUID, *, status: str, error_summary: str | None = None) -> None: ...
    async def add_result(self, payload: dict[str, Any]) -> None: ...
    async def load_run_work(self, run_id: UUID) -> dict[str, Any] | None: ...


class LatencyStore(Protocol):
    async def observe(self, model_key: str, latency_ms: int) -> None: ...
    async def observed_rank(self, model_key: str, fallback: int) -> int: ...


class ShadowRepository(Protocol):
    async def record(self, payload: dict[str, Any]) -> None: ...
    async def report(self) -> dict[str, Any]: ...

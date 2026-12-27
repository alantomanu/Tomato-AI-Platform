"""Compose Tomato gateway dependencies for a request."""

from __future__ import annotations

import os

from application.tomato.complete_chat import CompleteChat
from application.tomato.dashboard import TomatoDashboard
from application.tomato.eval_hooks import EvalHooks
from application.tomato.registry import EvalControl, PromptRegistry
from application.tomato.teams import TeamManagement
from infrastructure.adapters.cache.redis_client import create_redis_client
from infrastructure.adapters.eventing.redis.publisher import RedisEventPublisher
from infrastructure.tomato.advanced_store import (
    SqlAlchemyEvalJobRepository,
    SqlAlchemyGuardrailRepository,
    SqlAlchemyPromptRepository,
    SqlAlchemyShadowRepository,
)
from infrastructure.tomato.embeddings import FakeEmbeddingClient, GeminiEmbeddingClient
from infrastructure.tomato.providers import FakeChatProvider, GeminiChatProvider, GroqChatProvider
from infrastructure.tomato.queries import (
    SqlAlchemyDashboardRepository,
    SqlAlchemyEvalRepository,
)
from infrastructure.tomato.redis_runtime import (
    EVAL_EVENT_TYPE,
    SHADOW_EVENT_TYPE,
    InMemoryCircuitStore,
    InMemoryJobQueue,
    InMemoryLatencyStore,
    InMemoryLimitStore,
    InMemoryTraceQueue,
    RedisCircuitStore,
    RedisJobQueue,
    RedisLatencyStore,
    RedisLimitStore,
    RedisProviderQuotaStore,
    RedisTraceQueue,
)
from infrastructure.tomato.repositories import (
    SqlAlchemyApiKeyRepository,
    SqlAlchemyCatalogueRepository,
    SqlAlchemyTeamRepository,
)
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from api.tomato.hot_path_cache import (
    CachedApiKeyRepository,
    CachedCatalogueRepository,
    CachedGuardrailRepository,
    CachedPolicyRepository,
    CachedProviderQuotaRepository,
    FactoryApiKeyRepository,
    FactoryCatalogueRepository,
    FactoryGuardrailRepository,
    FactoryPolicyRepository,
    FactoryPromptRepository,
    FactoryProviderQuotaRepository,
    FactorySemanticCacheStore,
)
from api.tomato.settings import TomatoRuntimeSettings, load_tomato_settings

_publisher: RedisEventPublisher | None = None
_redis: Redis | None = None
_fake_limits = InMemoryLimitStore()
_fake_circuits = InMemoryCircuitStore()
_fake_queue = InMemoryTraceQueue()
_fake_eval_queue = InMemoryJobQueue()
_fake_shadow_queue = InMemoryJobQueue()
_fake_latency = InMemoryLatencyStore()


def tomato_settings() -> TomatoRuntimeSettings:
    return load_tomato_settings()


def use_fake_providers() -> bool:
    environment = (os.getenv("API_ENVIRONMENT") or os.getenv("ENVIRONMENT") or "").lower()
    if environment == "test":
        return True
    return (os.getenv("TOMATO_USE_FAKE_PROVIDERS") or "").lower() in {"1", "true", "yes"}


async def redis_client(redis_url: str) -> Redis:
    global _redis
    if _redis is None:
        _redis = create_redis_client(redis_url)
    return _redis


async def event_publisher(event_bus_dsn: str) -> RedisEventPublisher:
    global _publisher
    if _publisher is None:
        _publisher = RedisEventPublisher(redis_url=event_bus_dsn)
        await _publisher.connect()
    return _publisher


def build_providers(settings: TomatoRuntimeSettings) -> dict:
    if use_fake_providers():
        return {
            "gemini": FakeChatProvider("gemini", content="Gemini gateway test passed"),
            "groq": FakeChatProvider("groq", content="Groq gateway test passed"),
        }
    providers = {}
    if settings.gemini_api_key:
        providers["gemini"] = GeminiChatProvider(settings.gemini_api_key)
    if settings.groq_api_key:
        providers["groq"] = GroqChatProvider(settings.groq_api_key)
    return providers


async def build_complete_chat(
    *,
    redis_url: str,
    event_bus_dsn: str,
) -> CompleteChat:
    settings = tomato_settings()
    catalogue = CachedCatalogueRepository(FactoryCatalogueRepository())
    if use_fake_providers():
        limits = _fake_limits
        circuits = _fake_circuits
        queue = _fake_queue
        quota_store = None
    else:
        redis = await redis_client(redis_url)
        limits = RedisLimitStore(redis)
        circuits = RedisCircuitStore(
            redis,
            failure_threshold=settings.circuit_failure_threshold,
            open_duration_seconds=settings.circuit_open_seconds,
            half_open_max_calls=1,
        )
        queue = RedisTraceQueue(await event_publisher(event_bus_dsn))
        quota_store = RedisProviderQuotaStore(redis)
        latency = RedisLatencyStore(redis)
        shadow_queue = RedisJobQueue(await event_publisher(event_bus_dsn), SHADOW_EVENT_TYPE)
        embeddings = (
            FakeEmbeddingClient()
            if not settings.gemini_api_key
            else GeminiEmbeddingClient(settings.gemini_api_key)
        )
    if use_fake_providers():
        latency = _fake_latency
        shadow_queue = _fake_shadow_queue
        embeddings = FakeEmbeddingClient()
    return CompleteChat(
        catalogue=catalogue,
        providers=build_providers(settings),
        limits=limits,
        circuits=circuits,
        queue=queue,
        timeout_seconds=settings.provider_timeout_seconds,
        enqueue_timeout_seconds=settings.enqueue_timeout_seconds,
        max_retries=settings.max_retries,
        chaos_enabled=settings.chaos_enabled,
        default_team_rpm=settings.team_rpm,
        default_key_rpm=settings.key_rpm,
        policies=CachedPolicyRepository(FactoryPolicyRepository()),
        quotas=(
            None
            if use_fake_providers()
            else CachedProviderQuotaRepository(FactoryProviderQuotaRepository())
        ),
        quota_store=None if use_fake_providers() else quota_store,
        guardrails=CachedGuardrailRepository(FactoryGuardrailRepository()),
        cache=FactorySemanticCacheStore(),
        embeddings=embeddings,
        prompts=FactoryPromptRepository(),
        latency=latency,
        shadow_queue=shadow_queue,
        cache_enabled=settings.cache_enabled,
        shadow_model=settings.shadow_model or None,
    )


def build_team_management(session: AsyncSession) -> TeamManagement:
    settings = tomato_settings()
    return TeamManagement(
        teams=SqlAlchemyTeamRepository(session),
        keys=SqlAlchemyApiKeyRepository(session),
        catalogue=SqlAlchemyCatalogueRepository(session),
        pepper=settings.api_key_pepper,
    )


def build_dashboard(session: AsyncSession) -> TomatoDashboard:
    return TomatoDashboard(SqlAlchemyDashboardRepository(session))


def build_eval_hooks(session: AsyncSession) -> EvalHooks:
    return EvalHooks(build_team_management(session), SqlAlchemyEvalRepository(session))


def build_gateway_key_repository() -> CachedApiKeyRepository:
    return CachedApiKeyRepository(FactoryApiKeyRepository())


def build_key_repository(session: AsyncSession) -> SqlAlchemyApiKeyRepository:
    return SqlAlchemyApiKeyRepository(session)


def build_prompt_registry(session: AsyncSession) -> PromptRegistry:
    return PromptRegistry(SqlAlchemyPromptRepository(session))


async def build_eval_control(
    session: AsyncSession,
    *,
    event_bus_dsn: str,
) -> EvalControl:
    if use_fake_providers():
        queue = _fake_eval_queue
    else:
        queue = RedisJobQueue(await event_publisher(event_bus_dsn), EVAL_EVENT_TYPE)
    return EvalControl(SqlAlchemyEvalJobRepository(session), queue)


def build_guardrails(session: AsyncSession) -> SqlAlchemyGuardrailRepository:
    return SqlAlchemyGuardrailRepository(session)


def build_shadow_report(session: AsyncSession) -> SqlAlchemyShadowRepository:
    return SqlAlchemyShadowRepository(session)

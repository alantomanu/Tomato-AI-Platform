"""Compose Tomato gateway dependencies for a request."""

from __future__ import annotations

import os

from application.tomato.complete_chat import CompleteChat
from application.tomato.dashboard import TomatoDashboard
from application.tomato.eval_hooks import EvalHooks
from application.tomato.teams import TeamManagement
from infrastructure.adapters.cache.redis_client import create_redis_client
from infrastructure.adapters.eventing.redis.publisher import RedisEventPublisher
from infrastructure.tomato.providers import FakeChatProvider, GeminiChatProvider, GroqChatProvider
from infrastructure.tomato.queries import (
    SqlAlchemyDashboardRepository,
    SqlAlchemyEvalRepository,
    SqlAlchemyPolicyRepository,
)
from infrastructure.tomato.redis_runtime import (
    InMemoryCircuitStore,
    InMemoryLimitStore,
    InMemoryProviderQuotaStore,
    InMemoryTraceQueue,
    RedisCircuitStore,
    RedisLimitStore,
    RedisProviderQuotaStore,
    RedisTraceQueue,
)
from infrastructure.tomato.repositories import (
    SqlAlchemyApiKeyRepository,
    SqlAlchemyCatalogueRepository,
    SqlAlchemyProviderQuotaRepository,
    SqlAlchemyTeamRepository,
)
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from api.tomato.settings import TomatoRuntimeSettings, load_tomato_settings

_publisher: RedisEventPublisher | None = None
_redis: Redis | None = None
_fake_limits = InMemoryLimitStore()
_fake_circuits = InMemoryCircuitStore()
_fake_queue = InMemoryTraceQueue()
_fake_quotas = InMemoryProviderQuotaStore()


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
    session: AsyncSession,
    *,
    redis_url: str,
    event_bus_dsn: str,
) -> CompleteChat:
    settings = tomato_settings()
    catalogue = SqlAlchemyCatalogueRepository(session)
    await catalogue.ensure_default_catalogue(
        gemini_model=settings.gemini_model,
        groq_model=settings.groq_model,
    )
    if use_fake_providers():
        limits = _fake_limits
        circuits = _fake_circuits
        queue = _fake_queue
        quota_store = _fake_quotas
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
        policies=SqlAlchemyPolicyRepository(session),
        quotas=SqlAlchemyProviderQuotaRepository(session),
        quota_store=quota_store,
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


def build_key_repository(session: AsyncSession) -> SqlAlchemyApiKeyRepository:
    return SqlAlchemyApiKeyRepository(session)

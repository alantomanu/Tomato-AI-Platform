"""Bounded in-process caches for Tomato gateway hot-path reads."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar
from uuid import UUID

from application.tomato.ports import (
    ApiKeyRecord,
    CachedCompletion,
    CatalogueModel,
    GuardrailPolicy,
    ProviderQuota,
    ResolvedPrompt,
    RoutingPolicyRecord,
    TeamLimitPolicy,
)
from infrastructure.tomato.advanced_store import (
    SqlAlchemyGuardrailRepository,
    SqlAlchemyPromptRepository,
    SqlAlchemySemanticCacheStore,
)
from infrastructure.tomato.queries import SqlAlchemyPolicyRepository
from infrastructure.tomato.repositories import (
    SqlAlchemyApiKeyRepository,
    SqlAlchemyCatalogueRepository,
    SqlAlchemyProviderQuotaRepository,
)

from api.database.session import get_session_factory

_TTL_SECONDS = 15.0
_MAX_ENTRIES = 4096
T = TypeVar("T")


class _TtlStore:
    def __init__(self) -> None:
        self._values: dict[str, tuple[float, Any]] = {}
        self._inflight: dict[str, asyncio.Future[Any]] = {}

    def get(self, key: str) -> Any | None:
        row = self._values.get(key)
        if row is None:
            return None
        expires_at, value = row
        if expires_at <= time.monotonic():
            self._values.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        if len(self._values) >= _MAX_ENTRIES:
            self._evict()
        self._values[key] = (time.monotonic() + _TTL_SECONDS, value)

    async def get_or_load(self, key: str, loader: Callable[[], Awaitable[T]]) -> T:
        cached = self.get(key)
        if cached is not None:
            return cached
        pending = self._inflight.get(key)
        if pending is not None:
            return await pending
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Any] = loop.create_future()
        self._inflight[key] = future
        try:
            value = await loader()
            if value is not None:
                self.set(key, value)
            future.set_result(value)
            return value
        except Exception as exc:
            future.set_exception(exc)
            raise
        finally:
            self._inflight.pop(key, None)

    def _evict(self) -> None:
        now = time.monotonic()
        expired = [key for key, (expires_at, _) in self._values.items() if expires_at <= now]
        for key in expired:
            self._values.pop(key, None)
        if len(self._values) < _MAX_ENTRIES:
            return
        overflow = len(self._values) - (_MAX_ENTRIES // 2)
        for key in list(self._values)[:overflow]:
            self._values.pop(key, None)


_store = _TtlStore()


async def _with_session(loader: Callable[[Any], Awaitable[T]], *, write: bool = False) -> T:
    factory = get_session_factory()
    async with factory() as session:
        try:
            result = await loader(session)
            if write:
                await session.commit()
            else:
                await session.rollback()
            return result
        except Exception:
            await session.rollback()
            raise


class FactoryApiKeyRepository:
    async def get_by_hash(self, key_hash: str) -> ApiKeyRecord | None:
        return await _with_session(
            lambda session: SqlAlchemyApiKeyRepository(session).get_by_hash(key_hash)
        )


class FactoryCatalogueRepository:
    async def list_models(self) -> list[CatalogueModel]:
        return await _with_session(lambda session: SqlAlchemyCatalogueRepository(session).list_models())

    async def get_model_by_name(self, model_name: str) -> CatalogueModel | None:
        return await _with_session(
            lambda session: SqlAlchemyCatalogueRepository(session).get_model_by_name(model_name)
        )

    async def get_default_policy(self, team_id: UUID) -> RoutingPolicyRecord | None:
        return await _with_session(
            lambda session: SqlAlchemyCatalogueRepository(session).get_default_policy(team_id)
        )


class FactoryPolicyRepository:
    async def get_limits(self, team_id: UUID, api_key_id: UUID) -> TeamLimitPolicy:
        return await _with_session(
            lambda session: SqlAlchemyPolicyRepository(session).get_limits(team_id, api_key_id)
        )


class FactoryGuardrailRepository:
    async def get_policy(self, team_id: UUID) -> GuardrailPolicy:
        return await _with_session(
            lambda session: SqlAlchemyGuardrailRepository(session).get_policy(team_id)
        )


class FactoryProviderQuotaRepository:
    async def list_applicable(self, *, provider_id: UUID, model_id: UUID) -> list[ProviderQuota]:
        return await _with_session(
            lambda session: SqlAlchemyProviderQuotaRepository(session).list_applicable(
                provider_id=provider_id, model_id=model_id
            )
        )


class FactorySemanticCacheStore:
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
    ) -> CachedCompletion | None:
        return await _with_session(
            lambda session: SqlAlchemySemanticCacheStore(session).lookup(
                team_id=team_id,
                cache_key=cache_key,
                embedding=embedding,
                threshold=threshold,
                prompt_version_id=prompt_version_id,
                requested_model=requested_model,
                response_format_digest=response_format_digest,
            ),
            write=True,
        )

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
    ) -> None:
        await _with_session(
            lambda session: SqlAlchemySemanticCacheStore(session).store(
                team_id=team_id,
                cache_key=cache_key,
                request_text=request_text,
                embedding=embedding,
                response_payload=response_payload,
                threshold=threshold,
                ttl_seconds=ttl_seconds,
                provider_model_id=provider_model_id,
                prompt_version_id=prompt_version_id,
                requested_model=requested_model,
                response_format_digest=response_format_digest,
            ),
            write=True,
        )


class FactoryPromptRepository:
    async def resolve_active(self, team_id: UUID, slug: str) -> ResolvedPrompt | None:
        return await _with_session(
            lambda session: SqlAlchemyPromptRepository(session).resolve_active(team_id, slug)
        )


class CachedApiKeyRepository:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def get_by_hash(self, key_hash: str) -> ApiKeyRecord | None:
        return await _store.get_or_load(f"key:{key_hash}", lambda: self._inner.get_by_hash(key_hash))

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class CachedCatalogueRepository:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def list_models(self) -> list[CatalogueModel]:
        return await _store.get_or_load("catalogue:models", self._inner.list_models)

    async def get_model_by_name(self, model_name: str) -> CatalogueModel | None:
        models = await self.list_models()
        matches = [model for model in models if model.model_name == model_name]
        if not matches:
            return await self._inner.get_model_by_name(model_name)
        active = [model for model in matches if model.model_status == "active"]
        return (active or matches)[0]

    async def get_default_policy(self, team_id: UUID) -> RoutingPolicyRecord | None:
        return await _store.get_or_load(
            f"policy:{team_id}",
            lambda: self._inner.get_default_policy(team_id),
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class CachedPolicyRepository:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def get_limits(self, team_id: UUID, api_key_id: UUID) -> TeamLimitPolicy:
        return await _store.get_or_load(
            f"limits:{team_id}:{api_key_id}",
            lambda: self._inner.get_limits(team_id, api_key_id),
        )


class CachedGuardrailRepository:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def get_policy(self, team_id: UUID) -> GuardrailPolicy:
        return await _store.get_or_load(
            f"guardrail:{team_id}",
            lambda: self._inner.get_policy(team_id),
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class CachedProviderQuotaRepository:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def list_applicable(self, *, provider_id: UUID, model_id: UUID) -> list[ProviderQuota]:
        return await _store.get_or_load(
            f"quota:{provider_id}:{model_id}",
            lambda: self._inner.list_applicable(provider_id=provider_id, model_id=model_id),
        )

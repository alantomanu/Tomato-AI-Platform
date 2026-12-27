"""Redis-backed RPM limits, budget reservations, circuit breakers, and trace queue."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from domain.tomato.circuit_breaker import CircuitBreaker, CircuitState
from eventing.types import EventEnvelope, EventMetadata
from redis.asyncio import Redis

from infrastructure.adapters.eventing.redis.publisher import RedisEventPublisher

logger = logging.getLogger(__name__)

TRACE_EVENT_TYPE = "tomato.gateway.request.completed"
EVAL_EVENT_TYPE = "tomato.eval.run.requested"
SHADOW_EVENT_TYPE = "tomato.shadow.compare.requested"


class RedisLimitStore:
    def __init__(self, redis: Redis, *, fail_closed: bool = True) -> None:
        self._redis = redis
        self._fail_closed = fail_closed

    async def hit_rpm(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        try:
            count = await self._redis.incr(key)
            if count == 1:
                await self._redis.expire(key, window_seconds)
            return int(count) <= limit
        except Exception:
            logger.exception("RPM counter store unavailable")
            return not self._fail_closed

    async def reserve_budget(
        self, team_id: str, estimated_inr: Decimal, monthly_limit: Decimal | None
    ) -> bool:
        if monthly_limit is None:
            return True
        try:
            spent = Decimal(await self._redis.get(f"budget:spent:{team_id}") or "0")
            reserved = Decimal(await self._redis.get(f"budget:reserved:{team_id}") or "0")
            if spent + reserved + estimated_inr > monthly_limit:
                return False
            await self._redis.incrbyfloat(f"budget:reserved:{team_id}", float(estimated_inr))
            return True
        except Exception:
            logger.exception("Budget reservation store unavailable")
            return not self._fail_closed

    async def release_budget(self, team_id: str, estimated_inr: Decimal) -> None:
        try:
            await self._redis.incrbyfloat(f"budget:reserved:{team_id}", float(-estimated_inr))
        except Exception:
            logger.exception("Failed to release budget reservation")

    async def add_spend(self, team_id: str, amount_inr: Decimal) -> None:
        try:
            await self._redis.incrbyfloat(f"budget:spent:{team_id}", float(amount_inr))
        except Exception:
            logger.exception("Failed to record budget spend")

    async def add_tokens(self, team_id: str, tokens: int) -> None:
        try:
            await self._redis.incrby(f"budget:tokens:{team_id}", int(tokens))
        except Exception:
            logger.exception("Failed to record token usage")

    async def current_tokens(self, team_id: str) -> int:
        try:
            raw = await self._redis.get(f"budget:tokens:{team_id}")
            return int(raw or 0)
        except Exception:
            logger.exception("Token counter store unavailable")
            return 0 if not self._fail_closed else 10**12


def seconds_until_utc_midnight(now: datetime | None = None) -> int:
    current = now or datetime.now(UTC)
    tomorrow = (current + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, int((tomorrow - current).total_seconds()) + 60)


class RedisProviderQuotaStore:
    def __init__(self, redis: Redis, *, fail_closed: bool = True) -> None:
        self._redis = redis
        self._fail_closed = fail_closed

    async def try_acquire(
        self,
        *,
        scope: str,
        requests_per_minute: int | None,
        requests_per_day: int | None,
        tokens_per_minute: int | None,
        max_concurrent_requests: int | None,
    ) -> bool:
        acquired_concurrency = False
        try:
            if max_concurrent_requests is not None:
                key = f"quota:conc:{scope}"
                count = int(await self._redis.incr(key))
                if count == 1:
                    await self._redis.expire(key, 120)
                if count > max_concurrent_requests:
                    await self._redis.decr(key)
                    return False
                acquired_concurrency = True
            if requests_per_minute is not None and not await self._hit(
                f"quota:rpm:{scope}", requests_per_minute, 60
            ):
                await self.release_concurrency(
                    scope=scope, max_concurrent_requests=max_concurrent_requests
                )
                return False
            if requests_per_day is not None:
                day = datetime.now(UTC).strftime("%Y-%m-%d")
                if not await self._hit(
                    f"quota:rpd:{scope}:{day}",
                    requests_per_day,
                    seconds_until_utc_midnight(),
                ):
                    await self.release_concurrency(
                        scope=scope, max_concurrent_requests=max_concurrent_requests
                    )
                    return False
            if tokens_per_minute is not None:
                current = int(await self._redis.get(f"quota:tpm:{scope}") or 0)
                if current >= tokens_per_minute:
                    await self.release_concurrency(
                        scope=scope, max_concurrent_requests=max_concurrent_requests
                    )
                    return False
            return True
        except Exception:
            logger.exception("Provider quota store unavailable")
            if acquired_concurrency:
                try:
                    await self.release_concurrency(
                        scope=scope, max_concurrent_requests=max_concurrent_requests
                    )
                except Exception:
                    logger.exception("Failed to release provider concurrency after quota error")
            return not self._fail_closed

    async def release_concurrency(
        self, *, scope: str, max_concurrent_requests: int | None
    ) -> None:
        if max_concurrent_requests is None:
            return
        try:
            remaining = int(await self._redis.decr(f"quota:conc:{scope}"))
            if remaining < 0:
                await self._redis.set(f"quota:conc:{scope}", 0, ex=120)
        except Exception:
            logger.exception("Failed to release provider concurrency")

    async def add_tokens(
        self, *, scope: str, tokens: int, tokens_per_minute: int | None
    ) -> None:
        if tokens_per_minute is None or tokens <= 0:
            return
        try:
            key = f"quota:tpm:{scope}"
            count = int(await self._redis.incrby(key, int(tokens)))
            if count == tokens:
                await self._redis.expire(key, 60)
        except Exception:
            logger.exception("Failed to record provider token quota")

    async def _hit(self, key: str, limit: int, window_seconds: int) -> bool:
        count = int(await self._redis.incr(key))
        if count == 1:
            await self._redis.expire(key, window_seconds)
        return count <= limit


class RedisCircuitStore:
    def __init__(
        self,
        redis: Redis,
        *,
        failure_threshold: int,
        open_duration_seconds: int,
        half_open_max_calls: int,
    ) -> None:
        self._redis = redis
        self._failure_threshold = failure_threshold
        self._open_duration_seconds = open_duration_seconds
        self._half_open_max_calls = half_open_max_calls

    async def allow(self, provider_slug: str) -> bool:
        breaker = await self._load(provider_slug)
        allowed = breaker.allow_request(time.time())
        await self._save(provider_slug, breaker)
        return allowed

    async def record_success(self, provider_slug: str) -> None:
        breaker = await self._load(provider_slug)
        breaker.record_success()
        await self._save(provider_slug, breaker)

    async def record_failure(self, provider_slug: str) -> None:
        breaker = await self._load(provider_slug)
        breaker.record_failure(time.time())
        await self._save(provider_slug, breaker)

    async def _load(self, provider_slug: str) -> CircuitBreaker:
        raw = await self._redis.get(f"circuit:{provider_slug}")
        breaker = CircuitBreaker(
            failure_threshold=self._failure_threshold,
            open_duration_seconds=self._open_duration_seconds,
            half_open_max_calls=self._half_open_max_calls,
        )
        if not raw:
            return breaker
        data = json.loads(raw)
        raw_state = str(data.get("state") or CircuitState.CLOSED)
        try:
            breaker.state = CircuitState(raw_state)
        except ValueError:
            breaker.state = CircuitState.CLOSED
        breaker.consecutive_failures = int(data.get("consecutive_failures") or 0)
        opened_at = data.get("opened_at_epoch")
        breaker.opened_at_epoch = float(opened_at) if opened_at is not None else None
        breaker.half_open_calls = int(data.get("half_open_calls") or 0)
        return breaker

    async def _save(self, provider_slug: str, breaker: CircuitBreaker) -> None:
        await self._redis.set(
            f"circuit:{provider_slug}",
            json.dumps(
                {
                    "state": str(breaker.state),
                    "consecutive_failures": breaker.consecutive_failures,
                    "opened_at_epoch": breaker.opened_at_epoch,
                    "half_open_calls": breaker.half_open_calls,
                }
            ),
            ex=3600,
        )


class RedisTraceQueue:
    def __init__(self, publisher: RedisEventPublisher) -> None:
        self._publisher = publisher

    async def publish(self, event: dict[str, Any], timeout_seconds: float) -> bool:
        envelope = EventEnvelope(
            event_id=str(event.get("event_id") or uuid4()),
            event_type=TRACE_EVENT_TYPE,
            aggregate_id=str(event.get("request_id") or uuid4()),
            payload=event,
            metadata=EventMetadata(
                correlation_id=str(event.get("request_id") or uuid4()),
                timestamp=datetime.now(UTC),
                source="tomato-api",
            ),
        )
        try:
            result = await asyncio.wait_for(
                self._publisher.publish(envelope),
                timeout=timeout_seconds,
            )
            if not result.published:
                logger.error("Trace enqueue failed", extra={"request_id": event.get("request_id")})
            return bool(result.published)
        except Exception:
            logger.exception(
                "Trace enqueue timed out or failed",
                extra={"request_id": event.get("request_id")},
            )
            return False


class RedisJobQueue:
    def __init__(self, publisher: RedisEventPublisher, event_type: str) -> None:
        self._publisher = publisher
        self._event_type = event_type

    async def publish(self, event: dict[str, Any], timeout_seconds: float) -> bool:
        envelope = EventEnvelope(
            event_id=str(event.get("event_id") or uuid4()),
            event_type=self._event_type,
            aggregate_id=str(event.get("run_id") or event.get("request_id") or uuid4()),
            payload=event,
            metadata=EventMetadata(
                correlation_id=str(event.get("request_id") or event.get("run_id") or uuid4()),
                timestamp=datetime.now(UTC),
                source="tomato-api",
            ),
        )
        try:
            result = await asyncio.wait_for(self._publisher.publish(envelope), timeout=timeout_seconds)
            return bool(result.published)
        except Exception:
            logger.exception("Job enqueue failed", extra={"event_type": self._event_type})
            return False


class RedisLatencyStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def observe(self, model_key: str, latency_ms: int) -> None:
        try:
            key = f"latency:{model_key}"
            previous = await self._redis.get(key)
            if previous is None:
                value = float(latency_ms)
            else:
                value = (0.7 * float(previous)) + (0.3 * float(latency_ms))
            await self._redis.set(key, str(value), ex=3600)
        except Exception:
            logger.exception("Latency store unavailable")

    async def observed_rank(self, model_key: str, fallback: int) -> int:
        try:
            raw = await self._redis.get(f"latency:{model_key}")
            if raw is None:
                return fallback
            return max(1, int(round(float(raw))))
        except Exception:
            return fallback


class InMemoryLatencyStore:
    def __init__(self) -> None:
        self._values: dict[str, float] = {}

    async def observe(self, model_key: str, latency_ms: int) -> None:
        previous = self._values.get(model_key)
        self._values[model_key] = float(latency_ms) if previous is None else (0.7 * previous) + (0.3 * latency_ms)

    async def observed_rank(self, model_key: str, fallback: int) -> int:
        value = self._values.get(model_key)
        return fallback if value is None else max(1, int(round(value)))


class InMemoryLimitStore:
    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    async def hit_rpm(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key] <= limit

    async def reserve_budget(
        self, team_id: str, estimated_inr: Decimal, monthly_limit: Decimal | None
    ) -> bool:
        return True

    async def release_budget(self, team_id: str, estimated_inr: Decimal) -> None:
        return None

    async def add_spend(self, team_id: str, amount_inr: Decimal) -> None:
        return None

    async def add_tokens(self, team_id: str, tokens: int) -> None:
        return None

    async def current_tokens(self, team_id: str) -> int:
        return 0


class InMemoryProviderQuotaStore:
    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    async def try_acquire(
        self,
        *,
        scope: str,
        requests_per_minute: int | None,
        requests_per_day: int | None,
        tokens_per_minute: int | None,
        max_concurrent_requests: int | None,
    ) -> bool:
        if max_concurrent_requests is not None:
            key = f"conc:{scope}"
            self._counts[key] = self._counts.get(key, 0) + 1
            if self._counts[key] > max_concurrent_requests:
                self._counts[key] -= 1
                return False
        if requests_per_minute is not None:
            key = f"rpm:{scope}"
            self._counts[key] = self._counts.get(key, 0) + 1
            if self._counts[key] > requests_per_minute:
                await self.release_concurrency(
                    scope=scope, max_concurrent_requests=max_concurrent_requests
                )
                return False
        if requests_per_day is not None:
            key = f"rpd:{scope}"
            self._counts[key] = self._counts.get(key, 0) + 1
            if self._counts[key] > requests_per_day:
                await self.release_concurrency(
                    scope=scope, max_concurrent_requests=max_concurrent_requests
                )
                return False
        if tokens_per_minute is not None and self._counts.get(f"tpm:{scope}", 0) >= tokens_per_minute:
            await self.release_concurrency(
                scope=scope, max_concurrent_requests=max_concurrent_requests
            )
            return False
        return True

    async def release_concurrency(
        self, *, scope: str, max_concurrent_requests: int | None
    ) -> None:
        if max_concurrent_requests is None:
            return
        key = f"conc:{scope}"
        self._counts[key] = max(self._counts.get(key, 0) - 1, 0)

    async def add_tokens(
        self, *, scope: str, tokens: int, tokens_per_minute: int | None
    ) -> None:
        if tokens_per_minute is None or tokens <= 0:
            return
        key = f"tpm:{scope}"
        self._counts[key] = self._counts.get(key, 0) + int(tokens)


class InMemoryCircuitStore:
    def __init__(self) -> None:
        self._breakers: dict[str, CircuitBreaker] = {}

    def _breaker(self, slug: str) -> CircuitBreaker:
        if slug not in self._breakers:
            self._breakers[slug] = CircuitBreaker(5, 30, 1)
        return self._breakers[slug]

    async def allow(self, provider_slug: str) -> bool:
        return self._breaker(provider_slug).allow_request(time.time())

    async def record_success(self, provider_slug: str) -> None:
        self._breaker(provider_slug).record_success()

    async def record_failure(self, provider_slug: str) -> None:
        self._breaker(provider_slug).record_failure(time.time())


class InMemoryTraceQueue:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def publish(self, event: dict[str, Any], timeout_seconds: float) -> bool:
        self.events.append(event)
        return True


class InMemoryJobQueue(InMemoryTraceQueue):
    pass

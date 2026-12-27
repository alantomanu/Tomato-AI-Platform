"""Live chat completion orchestration for the Tomato gateway."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from domain.tomato.chat import ChatMessage, ChatRequest, validate_chat_request
from domain.tomato.errors import TomatoValidationError
from domain.tomato.routing import RoutingCandidate, select_routing_candidates

from application.tomato.ports import (
    ApiKeyRecord,
    CatalogueModel,
    CatalogueRepository,
    ChatProvider,
    CircuitStore,
    LimitStore,
    PolicyRepository,
    ProviderChatResult,
    ProviderError,
    ProviderQuota,
    ProviderQuotaRepository,
    ProviderQuotaStore,
    TeamLimitPolicy,
    TraceQueue,
)

_INR_PER_USD = Decimal("83.0")
_RETRYABLE = {"rate_limit", "unavailable", "timeout"}
_ESTIMATE_TOKENS = 512


class CompleteChat:
    def __init__(
        self,
        *,
        catalogue: CatalogueRepository,
        providers: dict[str, ChatProvider],
        limits: LimitStore,
        circuits: CircuitStore,
        queue: TraceQueue,
        timeout_seconds: float,
        enqueue_timeout_seconds: float,
        max_retries: int,
        chaos_enabled: bool,
        default_team_rpm: int,
        default_key_rpm: int,
        policies: PolicyRepository | None = None,
        quotas: ProviderQuotaRepository | None = None,
        quota_store: ProviderQuotaStore | None = None,
    ) -> None:
        self._catalogue = catalogue
        self._providers = providers
        self._limits = limits
        self._circuits = circuits
        self._queue = queue
        self._timeout_seconds = timeout_seconds
        self._enqueue_timeout_seconds = enqueue_timeout_seconds
        self._max_retries = max_retries
        self._chaos_enabled = chaos_enabled
        self._default_team_rpm = default_team_rpm
        self._default_key_rpm = default_key_rpm
        self._policies = policies
        self._quotas = quotas
        self._quota_store = quota_store

    async def execute(
        self,
        *,
        api_key: ApiKeyRecord,
        request: ChatRequest,
        request_id: str,
        chaos_provider: str | None,
    ) -> dict[str, Any]:
        validate_chat_request(request)
        policy = await self._load_policy(api_key)
        await self._enforce_limits(api_key, policy)
        reserved = await self._reserve_budget(api_key, policy)
        started = time.perf_counter()
        try:
            candidates = await self._resolve_candidates(api_key, request)
            if not candidates:
                raise TomatoValidationError("no eligible model is available", code="model_unavailable")

            attempts: list[dict[str, Any]] = []
            last_error: ProviderError | None = None
            quota_blocked = False
            for candidate in candidates:
                provider = self._providers.get(candidate.provider_slug)
                if provider is None:
                    continue
                if not await self._circuits.allow(candidate.provider_slug):
                    attempts.append(_attempt(candidate, "fallback", "failed", "circuit_open"))
                    continue
                held = await self._begin_quota(candidate)
                if held is None:
                    quota_blocked = True
                    attempts.append(
                        _attempt(
                            candidate,
                            "primary" if not attempts else "fallback",
                            "failed",
                            "provider_quota",
                        )
                    )
                    continue
                try:
                    if self._chaos_enabled and chaos_provider == candidate.provider_slug:
                        await self._circuits.record_failure(candidate.provider_slug)
                        attempts.append(
                            _attempt(
                                candidate,
                                "primary" if not attempts else "fallback",
                                "failed",
                                "chaos",
                            )
                        )
                        last_error = ProviderError("unavailable", "chaos failure", retryable=True)
                        continue
                    result, error, used_attempts = await self._call_with_retries(
                        provider, candidate, request, attempts_so_far=len(attempts)
                    )
                    attempts.extend(used_attempts)
                    _number_attempts(attempts)
                    if result is not None:
                        await self._record_quota_tokens(held, result)
                        await self._circuits.record_success(candidate.provider_slug)
                        payload = self._success_payload(
                            request_id=request_id,
                            api_key=api_key,
                            request=request,
                            candidate=candidate,
                            result=result,
                            attempts=attempts,
                            started=started,
                        )
                        await self._settle_budget(api_key, reserved, payload)
                        await self._publish(payload)
                        return payload["response"]
                    last_error = error
                    if error is not None:
                        await self._circuits.record_failure(candidate.provider_slug)
                finally:
                    await self._release_quota(held)

            failure = _failure_payload(
                request_id=request_id,
                api_key=api_key,
                request=request,
                attempts=attempts,
                started=started,
                last_error=last_error,
            )
            await self._publish(failure)
            if last_error is None and quota_blocked:
                raise TomatoValidationError(
                    "provider rate limit exceeded", code="provider_quota_exceeded"
                )
            raise last_error or ProviderError("unavailable", "All eligible providers failed")
        finally:
            if reserved is not None:
                await self._limits.release_budget(str(api_key.team_id), reserved)

    async def stream(
        self,
        *,
        api_key: ApiKeyRecord,
        request: ChatRequest,
        request_id: str,
        chaos_provider: str | None,
    ) -> AsyncIterator[str]:
        validate_chat_request(request)
        policy = await self._load_policy(api_key)
        await self._enforce_limits(api_key, policy)
        reserved = await self._reserve_budget(api_key, policy)
        started = time.perf_counter()
        attempts: list[dict[str, Any]] = []
        last_error: ProviderError | None = None
        quota_blocked = False
        try:
            candidates = await self._resolve_candidates(api_key, request)
            if not candidates:
                raise TomatoValidationError("no eligible model is available", code="model_unavailable")
            for candidate in candidates:
                provider = self._providers.get(candidate.provider_slug)
                if provider is None:
                    continue
                if not await self._circuits.allow(candidate.provider_slug):
                    attempts.append(_attempt(candidate, "fallback", "failed", "circuit_open"))
                    continue
                held = await self._begin_quota(candidate)
                if held is None:
                    quota_blocked = True
                    attempts.append(
                        _attempt(
                            candidate,
                            "primary" if not attempts else "fallback",
                            "failed",
                            "provider_quota",
                        )
                    )
                    continue
                try:
                    if self._chaos_enabled and chaos_provider == candidate.provider_slug:
                        await self._circuits.record_failure(candidate.provider_slug)
                        attempts.append(
                            _attempt(
                                candidate,
                                "primary" if not attempts else "fallback",
                                "failed",
                                "chaos",
                            )
                        )
                        last_error = ProviderError("unavailable", "chaos failure", retryable=True)
                        continue
                    try:
                        async for frame in self._stream_candidate(
                            provider=provider,
                            candidate=candidate,
                            request=request,
                            request_id=request_id,
                            api_key=api_key,
                            attempts=attempts,
                            started=started,
                            reserved=reserved,
                            held_quotas=held,
                        ):
                            yield frame
                        reserved = None
                        return
                    except ProviderError as exc:
                        last_error = exc
                        await self._circuits.record_failure(candidate.provider_slug)
                        if any(item.get("status") == "success" for item in attempts):
                            raise
                        if attempts and attempts[-1].get("latency_ms") and attempts[-1].get("status") != "failed":
                            raise
                finally:
                    await self._release_quota(held)
            failure = _failure_payload(
                request_id=request_id,
                api_key=api_key,
                request=request,
                attempts=attempts,
                started=started,
                last_error=last_error,
            )
            await self._publish(failure)
            if last_error is None and quota_blocked:
                raise TomatoValidationError(
                    "provider rate limit exceeded", code="provider_quota_exceeded"
                )
            raise last_error or ProviderError("unavailable", "All eligible providers failed")
        finally:
            if reserved is not None:
                await self._limits.release_budget(str(api_key.team_id), reserved)

    async def _stream_candidate(
        self,
        *,
        provider: ChatProvider,
        candidate: CatalogueModel,
        request: ChatRequest,
        request_id: str,
        api_key: ApiKeyRecord,
        attempts: list[dict[str, Any]],
        started: float,
        reserved: Decimal | None,
        held_quotas: list[tuple[str, ProviderQuota]] | None = None,
    ) -> AsyncIterator[str]:
        payload = _provider_payload(request, stream=True)
        created = int(datetime.now(UTC).timestamp())
        attempt_started = time.perf_counter()
        content_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        finish_reason = "stop"
        usage: dict[str, Any] | None = None
        first = True
        try:
            async for chunk in provider.stream(
                model=candidate.model_name,
                request=payload,
                timeout_seconds=self._timeout_seconds,
            ):
                delta = chunk.get("delta") or {}
                if delta.get("content"):
                    content_parts.append(str(delta["content"]))
                if delta.get("tool_calls"):
                    tool_calls.extend(delta["tool_calls"])
                if chunk.get("finish_reason"):
                    finish_reason = str(chunk["finish_reason"])
                if chunk.get("usage"):
                    usage = chunk["usage"]
                frame = {
                    "id": request_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": candidate.model_name,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"role": "assistant", **delta} if first else delta,
                            "finish_reason": None,
                        }
                    ],
                }
                first = False
                yield f"data: {frame_json(frame)}\n\n"
        except ProviderError:
            attempts.append(
                _attempt(
                    candidate,
                    "primary" if not attempts else "fallback",
                    "failed",
                    "unavailable",
                    latency_ms=int((time.perf_counter() - attempt_started) * 1000),
                )
            )
            _number_attempts(attempts)
            raise

        attempts.append(
            _attempt(
                candidate,
                "primary" if len(attempts) == 0 else "fallback",
                "success",
                None,
                latency_ms=int((time.perf_counter() - attempt_started) * 1000),
                input_tokens=(usage or {}).get("prompt_tokens"),
                output_tokens=(usage or {}).get("completion_tokens"),
            )
        )
        _number_attempts(attempts)
        await self._circuits.record_success(candidate.provider_slug)
        result = ProviderChatResult(
            content="".join(content_parts) or None,
            finish_reason=finish_reason,
            tool_calls=tool_calls,
            input_tokens=(usage or {}).get("prompt_tokens"),
            output_tokens=(usage or {}).get("completion_tokens"),
            raw_model=candidate.model_name,
        )
        if held_quotas:
            await self._record_quota_tokens(held_quotas, result)
        success = self._success_payload(
            request_id=request_id,
            api_key=api_key,
            request=request,
            candidate=candidate,
            result=result,
            attempts=attempts,
            started=started,
        )
        await self._settle_budget(api_key, reserved, success)
        await self._publish(success)
        done = {
            "id": request_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": candidate.model_name,
            "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}],
        }
        yield f"data: {frame_json(done)}\n\n"
        yield "data: [DONE]\n\n"

    async def _load_policy(self, api_key: ApiKeyRecord) -> TeamLimitPolicy:
        if self._policies is None:
            return TeamLimitPolicy(None, None, None, None, "hard")
        return await self._policies.get_limits(api_key.team_id, api_key.id)

    async def _enforce_limits(self, api_key: ApiKeyRecord, policy: TeamLimitPolicy) -> None:
        team_rpm = policy.team_rpm or self._default_team_rpm
        key_rpm = policy.key_rpm or self._default_key_rpm
        team_ok = await self._limits.hit_rpm(f"rpm:team:{api_key.team_id}", team_rpm)
        key_ok = await self._limits.hit_rpm(f"rpm:key:{api_key.id}", key_rpm)
        if not team_ok or not key_ok:
            raise TomatoValidationError("rate limit exceeded", code="rate_limit_exceeded")
        if policy.token_limit is not None:
            used = await self._limits.current_tokens(str(api_key.team_id))
            if used >= policy.token_limit:
                raise TomatoValidationError("token budget exceeded", code="budget_exceeded")

    async def _reserve_budget(
        self, api_key: ApiKeyRecord, policy: TeamLimitPolicy
    ) -> Decimal | None:
        if policy.monthly_budget_inr is None or policy.enforcement_type != "hard":
            return None
        estimated = Decimal("1.00")
        reserved = await self._limits.reserve_budget(
            str(api_key.team_id), estimated, policy.monthly_budget_inr
        )
        if not reserved:
            raise TomatoValidationError("budget exceeded", code="budget_exceeded")
        return estimated

    async def _settle_budget(
        self, api_key: ApiKeyRecord, reserved: Decimal | None, payload: dict[str, Any]
    ) -> None:
        usage = payload.get("usage") or {}
        spend = Decimal(str(usage.get("total_cost_inr") or "0"))
        tokens = int(usage.get("total_tokens") or 0)
        await self._limits.add_spend(str(api_key.team_id), spend)
        await self._limits.add_tokens(str(api_key.team_id), tokens)

    async def _resolve_candidates(
        self, api_key: ApiKeyRecord, request: ChatRequest
    ) -> list[CatalogueModel]:
        models = await self._catalogue.list_models()
        by_id = {str(model.model_id): model for model in models}
        require_tools = bool(request.tools)
        policy = await self._catalogue.get_default_policy(api_key.team_id)
        strategy = policy.strategy if policy else "cheapest"
        allowed_ids = {str(model_id) for model_id in (policy.model_ids_in_priority if policy else [])}
        pool = [model for model in models if not allowed_ids or str(model.model_id) in allowed_ids]
        ranked_auto = self._rank_models(
            pool,
            strategy,
            request,
            priority_ids=policy.model_ids_in_priority if policy else [],
        )
        auto_models = [by_id[item.model_id] for item in ranked_auto if item.model_id in by_id]
        if request.model != "auto":
            selected = await self._catalogue.get_model_by_name(request.model)
            if selected is None:
                raise TomatoValidationError("unknown model", code="unknown_model")
            if selected.model_status != "active" or selected.provider_status != "active":
                raise TomatoValidationError("model is disabled", code="model_unavailable")
            if request.stream and not selected.is_streaming_supported:
                raise TomatoValidationError("model does not support streaming", code="streaming_unsupported")
            if require_tools and not selected.is_tools_supported:
                raise TomatoValidationError("model does not support tools", code="tools_unsupported")
            fallback = [model for model in auto_models if model.model_id != selected.model_id]
            return [selected, *fallback]

        return auto_models

    async def _strategy(self, api_key: ApiKeyRecord) -> str:
        policy = await self._catalogue.get_default_policy(api_key.team_id)
        return policy.strategy if policy else "cheapest"

    def _rank_models(
        self,
        models: list[CatalogueModel],
        strategy: str,
        request: ChatRequest,
        priority_ids: list | None = None,
    ) -> list[RoutingCandidate]:
        priority_by_id = {
            str(model_id): index + 1 for index, model_id in enumerate(priority_ids or [])
        }
        return select_routing_candidates(
            [
                RoutingCandidate(
                    model_id=str(model.model_id),
                    provider_slug=model.provider_slug,
                    model_name=model.model_name,
                    priority=priority_by_id.get(str(model.model_id), index + 1),
                    input_price_per_million=model.input_price_per_million,
                    output_price_per_million=model.output_price_per_million,
                    quality_rank=model.quality_rank,
                    latency_rank=model.latency_rank,
                    is_streaming_supported=model.is_streaming_supported,
                    is_tools_supported=model.is_tools_supported,
                    is_enabled=True,
                    provider_status=model.provider_status,
                    model_status=model.model_status,
                    is_json_mode_supported=model.is_json_mode_supported,
                    has_pricing=model.has_pricing,
                )
                for index, model in enumerate(models)
            ],
            strategy=strategy,
            require_streaming=request.stream,
            require_tools=bool(request.tools),
            require_json_mode=bool(request.response_format),
        )

    async def _begin_quota(
        self, candidate: CatalogueModel
    ) -> list[tuple[str, ProviderQuota]] | None:
        if self._quotas is None or self._quota_store is None:
            return []
        held: list[tuple[str, ProviderQuota]] = []
        applicable = await self._quotas.list_applicable(
            provider_id=candidate.provider_id, model_id=candidate.model_id
        )
        for quota in applicable:
            scope = _quota_scope(quota)
            allowed = await self._quota_store.try_acquire(
                scope=scope,
                requests_per_minute=quota.requests_per_minute,
                requests_per_day=quota.requests_per_day,
                tokens_per_minute=quota.tokens_per_minute,
                max_concurrent_requests=quota.max_concurrent_requests,
            )
            if not allowed:
                await self._release_quota(held)
                return None
            held.append((scope, quota))
        return held

    async def _release_quota(self, held: list[tuple[str, ProviderQuota]]) -> None:
        if self._quota_store is None:
            return
        for scope, quota in held:
            await self._quota_store.release_concurrency(
                scope=scope, max_concurrent_requests=quota.max_concurrent_requests
            )

    async def _record_quota_tokens(
        self, held: list[tuple[str, ProviderQuota]], result: Any
    ) -> None:
        if self._quota_store is None:
            return
        tokens = int(result.input_tokens or 0) + int(result.output_tokens or 0)
        for scope, quota in held:
            await self._quota_store.add_tokens(
                scope=scope, tokens=tokens, tokens_per_minute=quota.tokens_per_minute
            )

    async def _call_with_retries(
        self,
        provider: ChatProvider,
        candidate: CatalogueModel,
        request: ChatRequest,
        attempts_so_far: int,
    ) -> tuple[Any, ProviderError | None, list[dict[str, Any]]]:
        payload = _provider_payload(request, stream=False)
        recorded: list[dict[str, Any]] = []
        last_error: ProviderError | None = None
        for retry in range(self._max_retries + 1):
            attempt_type = "primary" if attempts_so_far == 0 and retry == 0 else (
                "retry" if retry else "fallback"
            )
            started = time.perf_counter()
            try:
                result = await provider.complete(
                    model=candidate.model_name,
                    request=payload,
                    timeout_seconds=self._timeout_seconds,
                )
                recorded.append(
                    _attempt(
                        candidate,
                        attempt_type,
                        "success",
                        None,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                    )
                )
                return result, None, recorded
            except ProviderError as exc:
                last_error = exc
                recorded.append(
                    _attempt(
                        candidate,
                        attempt_type,
                        "timeout" if exc.category == "timeout" else "failed",
                        exc.category,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                        http_status=exc.http_status,
                    )
                )
                if not exc.retryable or exc.category not in _RETRYABLE:
                    break
                await asyncio.sleep(min(0.05 * (2**retry), 0.4))
        return None, last_error, recorded

    def _success_payload(
        self,
        *,
        request_id: str,
        api_key: ApiKeyRecord,
        request: ChatRequest,
        candidate: CatalogueModel,
        result: Any,
        attempts: list[dict[str, Any]],
        started: float,
    ) -> dict[str, Any]:
        usage_source = "provider_reported"
        input_tokens = result.input_tokens
        output_tokens = result.output_tokens
        if input_tokens is None or output_tokens is None:
            usage_source = "estimated"
            input_tokens = input_tokens if input_tokens is not None else _ESTIMATE_TOKENS
            output_tokens = output_tokens if output_tokens is not None else 0
        input_cost = (Decimal(input_tokens) / Decimal(1_000_000)) * candidate.input_price_per_million
        output_cost = (Decimal(output_tokens) / Decimal(1_000_000)) * candidate.output_price_per_million
        total_cost = input_cost + output_cost
        total_inr = total_cost if candidate.currency == "INR" else total_cost * _INR_PER_USD
        created = int(datetime.now(UTC).timestamp())
        message: dict[str, Any] = {"role": "assistant", "content": result.content}
        if result.tool_calls:
            message["tool_calls"] = result.tool_calls
            message["content"] = result.content
        response = {
            "id": request_id,
            "object": "chat.completion",
            "created": created,
            "model": candidate.model_name,
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": result.finish_reason,
                }
            ],
            "usage": {
                "prompt_tokens": input_tokens,
                "completion_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            },
        }
        return {
            "event_id": str(uuid.uuid4()),
            "request_id": request_id,
            "team_id": str(api_key.team_id),
            "api_key_id": str(api_key.id),
            "requested_model": request.model,
            "selected_model_id": str(candidate.model_id),
            "provider_id": str(candidate.provider_id),
            "request_status": "success",
            "is_streaming": request.stream,
            "is_cache_hit": False,
            "is_fallback_used": any(item["attempt_type"] == "fallback" for item in attempts),
            "total_latency_ms": int((time.perf_counter() - started) * 1000),
            "attempts": attempts,
            "usage": {
                "provider_attempt_number": attempts[-1]["attempt_number"] if attempts else 1,
                "model_id": str(candidate.model_id),
                "model_pricing_id": str(candidate.pricing_id) if candidate.pricing_id else None,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "input_cost": str(input_cost),
                "output_cost": str(output_cost),
                "total_cost": str(total_cost),
                "currency": candidate.currency,
                "total_cost_inr": str(total_inr),
                "usage_source": usage_source,
            },
            "response": response,
        }

    async def _publish(self, payload: dict[str, Any]) -> None:
        event = {key: value for key, value in payload.items() if key != "response"}
        try:
            published = await self._queue.publish(event, self._enqueue_timeout_seconds)
            if not published:
                payload["enqueue_failed"] = True
        except Exception:
            payload["enqueue_failed"] = True


def chat_request_from_payload(payload: dict[str, Any]) -> ChatRequest:
    raw_messages = payload.get("messages")
    if not isinstance(raw_messages, list):
        raise TomatoValidationError("messages is required", code="missing_messages")
    messages: list[ChatMessage] = []
    for item in raw_messages:
        if not isinstance(item, dict) or "role" not in item:
            raise TomatoValidationError("invalid message", code="invalid_message")
        messages.append(
            ChatMessage(
                role=str(item.get("role")),
                content=item.get("content") if isinstance(item.get("content"), str) else None,
                name=item.get("name"),
                tool_call_id=item.get("tool_call_id"),
                tool_calls=item.get("tool_calls") if isinstance(item.get("tool_calls"), list) else None,
            )
        )
    tools = payload.get("tools") if isinstance(payload.get("tools"), list) else []
    return ChatRequest(
        model=str(payload.get("model") or ""),
        messages=messages,
        stream=bool(payload.get("stream")),
        tools=tools,
        tool_choice=payload.get("tool_choice"),
        temperature=payload.get("temperature"),
        max_tokens=payload.get("max_tokens"),
        response_format=payload.get("response_format")
        if isinstance(payload.get("response_format"), dict)
        else None,
    )


def _provider_payload(request: ChatRequest, *, stream: bool) -> dict[str, Any]:
    messages = []
    for message in request.messages:
        row: dict[str, Any] = {"role": message.role, "content": message.content}
        if message.tool_call_id:
            row["tool_call_id"] = message.tool_call_id
        if message.tool_calls:
            row["tool_calls"] = message.tool_calls
        if message.name:
            row["name"] = message.name
        messages.append(row)
    payload: dict[str, Any] = {"messages": messages, "stream": stream}
    if request.tools:
        payload["tools"] = request.tools
    if request.tool_choice is not None:
        payload["tool_choice"] = request.tool_choice
    if request.temperature is not None:
        payload["temperature"] = request.temperature
    if request.max_tokens is not None:
        payload["max_tokens"] = request.max_tokens
    return payload


def _quota_scope(quota: ProviderQuota) -> str:
    if quota.model_name:
        return f"{quota.provider_slug}:{quota.model_name}"
    return quota.provider_slug


def _number_attempts(attempts: list[dict[str, Any]]) -> None:
    for index, attempt in enumerate(attempts, start=1):
        attempt["attempt_number"] = index


def _failure_payload(
    *,
    request_id: str,
    api_key: ApiKeyRecord,
    request: ChatRequest,
    attempts: list[dict[str, Any]],
    started: float,
    last_error: ProviderError | None,
) -> dict[str, Any]:
    _number_attempts(attempts)
    return {
        "event_id": str(uuid.uuid4()),
        "request_id": request_id,
        "team_id": str(api_key.team_id),
        "api_key_id": str(api_key.id),
        "requested_model": request.model,
        "request_status": "failed",
        "is_streaming": request.stream,
        "is_fallback_used": len(attempts) > 1,
        "total_latency_ms": int((time.perf_counter() - started) * 1000),
        "error_code": last_error.category if last_error else "unavailable",
        "error_message": "All eligible providers failed",
        "attempts": attempts,
        "usage": None,
    }


def frame_json(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, default=str)


def _attempt(
    candidate: CatalogueModel,
    attempt_type: str,
    status: str,
    error_code: str | None,
    *,
    latency_ms: int | None = None,
    http_status: int | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
) -> dict[str, Any]:
    return {
        "provider_id": str(candidate.provider_id),
        "model_id": str(candidate.model_id),
        "provider_slug": candidate.provider_slug,
        "model_name": candidate.model_name,
        "attempt_number": 0,
        "attempt_type": attempt_type,
        "status": status,
        "http_status_code": http_status,
        "latency_ms": latency_ms,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "error_code": error_code,
        "started_at": datetime.now(UTC).isoformat(),
    }

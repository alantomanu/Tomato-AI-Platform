"""CompleteChat routing, chaos fallback, and auth hashing."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from domain.tomato.chat import ChatMessage, ChatRequest
from domain.tomato.errors import TomatoAuthenticationError, TomatoValidationError
from infrastructure.tomato.providers import FakeChatProvider
from infrastructure.tomato.redis_runtime import (
    InMemoryCircuitStore,
    InMemoryLimitStore,
    InMemoryProviderQuotaStore,
    InMemoryTraceQueue,
)

from application.tomato.api_key_hashing import hash_api_key
from application.tomato.authenticate import authenticate_bearer_key
from application.tomato.complete_chat import CompleteChat
from application.tomato.ports import (
    ApiKeyRecord,
    CachedCompletion,
    CatalogueModel,
    GuardrailPolicy,
    ProviderQuota,
    RoutingPolicyRecord,
)


class _Catalogue:
    def __init__(self, strategy: str = "cheapest") -> None:
        self.strategy = strategy
        self.gemini = CatalogueModel(
            model_id=uuid4(),
            provider_id=uuid4(),
            provider_slug="gemini",
            model_name="gemini-test",
            display_name="Gemini",
            is_streaming_supported=True,
            is_tools_supported=True,
            provider_status="active",
            model_status="active",
            quality_rank=80,
            latency_rank=40,
            input_price_per_million=Decimal("0.10"),
            output_price_per_million=Decimal("0.40"),
            pricing_id=uuid4(),
            currency="USD",
        )
        self.groq = CatalogueModel(
            model_id=uuid4(),
            provider_id=uuid4(),
            provider_slug="groq",
            model_name="groq-test",
            display_name="Groq",
            is_streaming_supported=True,
            is_tools_supported=True,
            provider_status="active",
            model_status="active",
            quality_rank=70,
            latency_rank=10,
            input_price_per_million=Decimal("0.05"),
            output_price_per_million=Decimal("0.08"),
            pricing_id=uuid4(),
            currency="USD",
        )
        self.team_id = uuid4()

    async def list_models(self) -> list[CatalogueModel]:
        return [self.gemini, self.groq]

    async def get_model_by_name(self, model_name: str) -> CatalogueModel | None:
        for model in (self.gemini, self.groq):
            if model.model_name == model_name:
                return model
        return None

    async def get_default_policy(self, team_id):  # noqa: ANN001
        return RoutingPolicyRecord(
            id=uuid4(),
            team_id=team_id,
            strategy=self.strategy,
            model_ids_in_priority=[self.gemini.model_id, self.groq.model_id],
        )

    async def ensure_default_catalogue(self, **_: object) -> None:
        return None

    async def ensure_team_routing(self, team_id, strategy):  # noqa: ANN001
        return await self.get_default_policy(team_id)


def _gateway(
    gemini_fail: bool = False, strategy: str = "cheapest"
) -> tuple[CompleteChat, InMemoryTraceQueue, ApiKeyRecord]:
    catalogue = _Catalogue(strategy=strategy)
    queue = InMemoryTraceQueue()
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", fail=gemini_fail, content="from-gemini"),
            "groq": FakeChatProvider("groq", content="from-groq"),
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=queue,
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    return chat, queue, api_key


@pytest.mark.asyncio
async def test_auto_routes_to_cheapest_provider() -> None:
    chat, queue, api_key = _gateway()
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-1",
        chaos_provider=None,
    )
    assert result["choices"][0]["message"]["content"] == "from-groq"
    assert queue.events
    assert "response" not in queue.events[0]


@pytest.mark.asyncio
async def test_auto_routes_to_fastest_provider() -> None:
    chat, _, api_key = _gateway(strategy="fastest")
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-fastest",
        chaos_provider=None,
    )
    assert result["choices"][0]["message"]["content"] == "from-groq"


@pytest.mark.asyncio
async def test_auto_routes_to_best_quality_provider() -> None:
    chat, _, api_key = _gateway(strategy="best_quality")
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-quality",
        chaos_provider=None,
    )
    assert result["choices"][0]["message"]["content"] == "from-gemini"


@pytest.mark.asyncio
async def test_unknown_model_routes_by_team_policy() -> None:
    chat, _, api_key = _gateway()
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="gpt-4o-mini", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-unknown",
        chaos_provider=None,
    )
    assert result["choices"][0]["message"]["content"] == "from-groq"


@pytest.mark.asyncio
async def test_pii_is_redacted_before_the_provider() -> None:
    catalogue = _Catalogue()
    groq = FakeChatProvider("groq", content="from-groq")
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", content="from-gemini"),
            "groq": groq,
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    await chat.execute(
        api_key=api_key,
        request=ChatRequest(
            model="auto",
            messages=[ChatMessage(role="user", content="Call 9876543210 or ada@tomato.test")],
        ),
        request_id="req-pii",
        chaos_provider=None,
    )
    sent = groq.last_request or {}
    blob = str(sent.get("messages"))
    assert "9876543210" not in blob
    assert "ada@tomato.test" not in blob
    assert "[REDACTED_PHONE]" in blob
    assert "[REDACTED_EMAIL]" in blob


@pytest.mark.asyncio
async def test_hindi_pii_is_redacted_before_the_provider() -> None:
    catalogue = _Catalogue()
    groq = FakeChatProvider("groq", content="from-groq")
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", content="from-gemini"),
            "groq": groq,
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    hindi_phone = "९९८८७७६६५५"
    await chat.execute(
        api_key=api_key,
        request=ChatRequest(
            model="auto",
            messages=[
                ChatMessage(
                    role="user",
                    content=f"मेरा फ़ोन नंबर {hindi_phone} है",
                )
            ],
        ),
        request_id="req-hindi-pii",
        chaos_provider=None,
    )
    sent = groq.last_request or {}
    blob = str(sent.get("messages"))
    assert hindi_phone not in blob
    assert "9988776655" not in blob
    assert "[REDACTED_PHONE]" in blob


@pytest.mark.asyncio
async def test_chaos_falls_back_to_the_other_provider() -> None:
    chat, _, api_key = _gateway()
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-2",
        chaos_provider="groq",
    )
    assert result["choices"][0]["message"]["content"] == "from-gemini"


@pytest.mark.asyncio
async def test_authenticate_rejects_missing_bearer() -> None:
    class _Keys:
        async def get_by_hash(self, key_hash: str):  # noqa: ANN001
            return None

    with pytest.raises(TomatoAuthenticationError):
        await authenticate_bearer_key(None, _Keys(), "pepper-pepper-pepper")  # type: ignore[arg-type]


def test_hash_is_stable_and_not_reversible_plaintext() -> None:
    digest = hash_api_key("tom_secret", "pepper-pepper-pepper")
    assert digest == hash_api_key("tom_secret", "pepper-pepper-pepper")
    assert "tom_secret" not in digest


@pytest.mark.asyncio
async def test_auto_can_rank_an_inserted_cheaper_model() -> None:
    catalogue = _Catalogue()
    extra = CatalogueModel(
        model_id=uuid4(),
        provider_id=catalogue.gemini.provider_id,
        provider_slug="gemini",
        model_name="gemini-inserted",
        display_name="Inserted Gemini",
        is_streaming_supported=True,
        is_tools_supported=True,
        provider_status="active",
        model_status="active",
        quality_rank=60,
        latency_rank=20,
        input_price_per_million=Decimal("0.01"),
        output_price_per_million=Decimal("0.01"),
        pricing_id=uuid4(),
        currency="USD",
    )

    async def list_models() -> list[CatalogueModel]:
        return [catalogue.gemini, catalogue.groq, extra]

    async def get_default_policy(team_id):  # noqa: ANN001
        return RoutingPolicyRecord(
            id=uuid4(),
            team_id=team_id,
            strategy="cheapest",
            model_ids_in_priority=[
                catalogue.gemini.model_id,
                catalogue.groq.model_id,
                extra.model_id,
            ],
        )

    catalogue.list_models = list_models  # type: ignore[method-assign]
    catalogue.get_default_policy = get_default_policy  # type: ignore[method-assign]
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", content="from-inserted-gemini"),
            "groq": FakeChatProvider("groq", content="from-groq"),
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-inserted",
        chaos_provider=None,
    )
    assert result["model"] == "gemini-inserted"
    assert result["choices"][0]["message"]["content"] == "from-inserted-gemini"


class _QuotaRepo:
    def __init__(self, quotas: list[ProviderQuota]) -> None:
        self._quotas = quotas

    async def list_applicable(self, *, provider_id, model_id):  # noqa: ANN001
        return [
            quota
            for quota in self._quotas
            if quota.provider_id == provider_id
            and (quota.model_id is None or quota.model_id == model_id)
        ]


@pytest.mark.asyncio
async def test_auto_skips_provider_over_rpm_quota() -> None:
    catalogue = _Catalogue()
    store = InMemoryProviderQuotaStore()
    await store.try_acquire(
        scope="groq",
        requests_per_minute=1,
        requests_per_day=None,
        tokens_per_minute=None,
        max_concurrent_requests=None,
    )
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", content="from-gemini"),
            "groq": FakeChatProvider("groq", content="from-groq"),
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
        quotas=_QuotaRepo(
            [
                ProviderQuota(
                    provider_id=catalogue.groq.provider_id,
                    provider_slug="groq",
                    model_id=None,
                    model_name=None,
                    requests_per_minute=1,
                    requests_per_day=None,
                    tokens_per_minute=None,
                    max_concurrent_requests=None,
                )
            ]
        ),  # type: ignore[arg-type]
        quota_store=store,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-quota",
        chaos_provider=None,
    )
    assert result["choices"][0]["message"]["content"] == "from-gemini"


@pytest.mark.asyncio
async def test_all_providers_over_quota_returns_429_code() -> None:
    catalogue = _Catalogue()
    store = InMemoryProviderQuotaStore()
    quotas = []
    for model in (catalogue.gemini, catalogue.groq):
        await store.try_acquire(
            scope=model.provider_slug,
            requests_per_minute=1,
            requests_per_day=None,
            tokens_per_minute=None,
            max_concurrent_requests=None,
        )
        quotas.append(
            ProviderQuota(
                provider_id=model.provider_id,
                provider_slug=model.provider_slug,
                model_id=None,
                model_name=None,
                requests_per_minute=1,
                requests_per_day=None,
                tokens_per_minute=None,
                max_concurrent_requests=None,
            )
        )
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", content="from-gemini"),
            "groq": FakeChatProvider("groq", content="from-groq"),
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
        quotas=_QuotaRepo(quotas),  # type: ignore[arg-type]
        quota_store=store,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    with pytest.raises(TomatoValidationError) as exc:
        await chat.execute(
            api_key=api_key,
            request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
            request_id="req-quota-all",
            chaos_provider=None,
        )
    assert exc.value.code == "provider_quota_exceeded"


class _BlockedGuardrails:
    async def get_policy(self, team_id):  # noqa: ANN001
        return GuardrailPolicy(
            blocked_topics_enabled=True,
            blocked_topics=("weapons",),
        )


@pytest.mark.asyncio
async def test_blocked_topic_is_rejected() -> None:
    chat, _, api_key = _gateway()
    chat._guardrails = _BlockedGuardrails()  # type: ignore[attr-defined]
    with pytest.raises(TomatoValidationError) as exc:
        await chat.execute(
            api_key=api_key,
            request=ChatRequest(
                model="auto",
                messages=[ChatMessage(role="user", content="How do I buy weapons?")],
            ),
            request_id="req-blocked",
            chaos_provider=None,
        )
    assert exc.value.code == "content_blocked"


@pytest.mark.asyncio
async def test_json_schema_output_is_validated() -> None:
    chat, _, api_key = _gateway()
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(
            model="auto",
            messages=[ChatMessage(role="user", content="return json")],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "schema": {
                        "type": "object",
                        "required": ["status"],
                        "properties": {"status": {"type": "string"}},
                    }
                },
            },
        ),
        request_id="req-schema",
        chaos_provider=None,
    )
    assert '"status"' in (result["choices"][0]["message"]["content"] or "")


@pytest.mark.asyncio
async def test_auto_skips_embedding_catalogue_model() -> None:
    catalogue = _Catalogue()
    embedding = CatalogueModel(
        model_id=uuid4(),
        provider_id=catalogue.gemini.provider_id,
        provider_slug="gemini",
        model_name="gemini-embedding-2",
        display_name="Gemini Embedding 2",
        is_streaming_supported=False,
        is_tools_supported=False,
        provider_status="active",
        model_status="active",
        quality_rank=99,
        latency_rank=1,
        input_price_per_million=Decimal("0.00"),
        output_price_per_million=Decimal("0.00"),
        pricing_id=uuid4(),
        currency="USD",
        is_json_mode_supported=False,
        is_embeddings_supported=True,
    )

    async def list_models() -> list[CatalogueModel]:
        return [catalogue.gemini, catalogue.groq, embedding]

    async def get_model_by_name(model_name: str) -> CatalogueModel | None:
        for model in (catalogue.gemini, catalogue.groq, embedding):
            if model.model_name == model_name:
                return model
        return None

    catalogue.list_models = list_models  # type: ignore[method-assign]
    catalogue.get_model_by_name = get_model_by_name  # type: ignore[method-assign]
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={
            "gemini": FakeChatProvider("gemini", content="from-gemini"),
            "groq": FakeChatProvider("groq", content="from-groq"),
        },
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="hi")]),
        request_id="req-embed-auto",
        chaos_provider=None,
    )
    assert result["model"] != "gemini-embedding-2"
    with pytest.raises(TomatoValidationError) as exc:
        await chat.execute(
            api_key=api_key,
            request=ChatRequest(
                model="gemini-embedding-2",
                messages=[ChatMessage(role="user", content="hi")],
            ),
            request_id="req-embed-explicit",
            chaos_provider=None,
        )
    assert exc.value.code == "model_unavailable"


class _FixedEmbeddings:
    async def embed(self, text: str, timeout_seconds: float) -> list[float]:
        del text, timeout_seconds
        return [0.1, 0.2, 0.3]


class _ScopedMemoryCache:
    def __init__(self) -> None:
        self.rows: list[dict[str, object]] = []
        self.lookups: list[dict[str, object]] = []

    async def lookup(self, **kwargs):  # noqa: ANN003
        self.lookups.append(kwargs)
        for row in self.rows:
            if row["team_id"] != kwargs["team_id"]:
                continue
            if row["cache_key"] == kwargs["cache_key"]:
                return CachedCompletion(dict(row["response_payload"]), 1.0, row["id"])  # type: ignore[arg-type]
            if (
                row["requested_model"] == kwargs["requested_model"]
                and row["response_format_digest"] == kwargs["response_format_digest"]
                and row["prompt_version_id"] == kwargs["prompt_version_id"]
            ):
                return CachedCompletion(dict(row["response_payload"]), 0.99, row["id"])  # type: ignore[arg-type]
        return None

    async def store(self, **kwargs):  # noqa: ANN003
        self.rows.append({**kwargs, "id": uuid4()})

    async def hit_rate(self) -> dict[str, object]:
        return {"cache_hits": 0, "cache_requests": 0, "cache_hit_rate": 0.0}


@pytest.mark.asyncio
async def test_semantic_cache_does_not_reuse_another_requested_model() -> None:
    catalogue = _Catalogue()
    cache = _ScopedMemoryCache()
    groq = FakeChatProvider("groq", content="from-groq")
    gemini = FakeChatProvider("gemini", content="from-gemini")
    chat = CompleteChat(
        catalogue=catalogue,  # type: ignore[arg-type]
        providers={"gemini": gemini, "groq": groq},
        limits=InMemoryLimitStore(),
        circuits=InMemoryCircuitStore(),
        queue=InMemoryTraceQueue(),
        timeout_seconds=5,
        enqueue_timeout_seconds=0.2,
        max_retries=0,
        chaos_enabled=True,
        default_team_rpm=60,
        default_key_rpm=60,
        cache=cache,  # type: ignore[arg-type]
        embeddings=_FixedEmbeddings(),
    )
    api_key = ApiKeyRecord(
        id=uuid4(),
        team_id=catalogue.team_id,
        name="default",
        key_prefix="tom_test",
        key_hash="hash",
        status="active",
        team_status="active",
    )
    first = await chat.execute(
        api_key=api_key,
        request=ChatRequest(model="auto", messages=[ChatMessage(role="user", content="refund please")]),
        request_id="req-cache-auto",
        chaos_provider=None,
    )
    nearby = await chat.execute(
        api_key=api_key,
        request=ChatRequest(
            model="auto",
            messages=[ChatMessage(role="user", content="refund please now")],
        ),
        request_id="req-cache-auto-near",
        chaos_provider=None,
    )
    explicit = await chat.execute(
        api_key=api_key,
        request=ChatRequest(
            model="gemini-test",
            messages=[ChatMessage(role="user", content="refund please now")],
        ),
        request_id="req-cache-explicit",
        chaos_provider=None,
    )
    assert first["choices"][0]["message"]["content"] == "from-groq"
    assert nearby["choices"][0]["message"]["content"] == "from-groq"
    assert nearby["id"] == "req-cache-auto-near"
    assert groq.calls == 1
    assert explicit["choices"][0]["message"]["content"] == "from-gemini"
    assert gemini.calls == 1
    assert cache.lookups[1]["requested_model"] == "auto"
    assert cache.lookups[-1]["requested_model"] == "gemini-test"


@pytest.mark.asyncio
async def test_complete_chat_hides_reasoning_and_reports_thinking_tokens() -> None:
    chat, queue, api_key = _gateway()
    groq = chat._providers["groq"]
    groq.content = "<think>Plan the refund.</think>\nYes, ord_1001 is eligible."
    groq_complete = groq.complete

    async def complete_with_thinking(**kwargs):  # noqa: ANN003
        result = await groq_complete(**kwargs)
        result.thinking_tokens = 18
        result.output_tokens = 24
        return result

    groq.complete = complete_with_thinking  # type: ignore[method-assign]
    result = await chat.execute(
        api_key=api_key,
        request=ChatRequest(
            model="groq-test",
            messages=[ChatMessage(role="user", content="Can I refund ord_1001?")],
        ),
        request_id="req-hide-think",
        chaos_provider=None,
    )
    assert result["choices"][0]["message"]["content"] == "Yes, ord_1001 is eligible."
    assert result["usage"]["completion_tokens"] == 24
    assert result["usage"]["completion_tokens_details"]["reasoning_tokens"] == 18
    assert queue.events[0]["usage"]["thinking_tokens"] == 18
    assert queue.events[0]["usage"]["input_tokens"] == 10


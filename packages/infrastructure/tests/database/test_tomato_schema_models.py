"""Tomato schema model metadata checks."""

from __future__ import annotations

# Import registers Tomato tables on Base.metadata.
import infrastructure.database.tomato_models  # noqa: F401
from infrastructure.database.models import Base
from infrastructure.database.pgvector_type import Vector
from infrastructure.database.tomato_models import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL_NAME,
    TOMATO_TABLE_NAMES,
    ApiKey,
    ProviderAttempt,
    ProviderRateLimit,
    SemanticCacheEntry,
    UsageRecord,
)


def test_tomato_tables_are_registered_on_metadata() -> None:
    registered = set(Base.metadata.tables)
    missing = [name for name in TOMATO_TABLE_NAMES if name not in registered]
    assert missing == []
    assert len(TOMATO_TABLE_NAMES) == 25


def test_api_keys_store_hash_not_raw_secret() -> None:
    columns = set(ApiKey.__table__.c.keys())
    assert "key_hash" in columns
    assert "key_prefix" in columns
    assert "raw_key" not in columns
    assert "api_key" not in columns
    assert "secret" not in columns


def test_semantic_cache_uses_gemini_embedding_2_dimensions() -> None:
    embedding = SemanticCacheEntry.__table__.c.embedding
    assert isinstance(embedding.type, Vector)
    assert embedding.type.dimensions == EMBEDDING_DIMENSIONS == 3072
    assert EMBEDDING_MODEL_NAME == "gemini-embedding-2"
    assert "team_id" in SemanticCacheEntry.__table__.c
    assert "source_text_hash" in SemanticCacheEntry.__table__.c
    assert "requested_model" in SemanticCacheEntry.__table__.c
    assert "response_format_digest" in SemanticCacheEntry.__table__.c
    index_names = {index.name for index in SemanticCacheEntry.__table__.indexes}
    assert "ix_semantic_cache_team_requested_model_expires" in index_names
    assert not any("hnsw" in (name or "").lower() for name in index_names)
    assert not any("ivfflat" in (name or "").lower() for name in index_names)


def test_boolean_columns_use_is_prefix() -> None:
    expected = {
        "models": {
            "is_streaming_supported",
            "is_tools_supported",
            "is_json_mode_supported",
            "is_embeddings_supported",
        },
        "routing_policies": {"is_default"},
        "routing_policy_models": {"is_enabled"},
        "request_traces": {"is_streaming", "is_cache_hit", "is_fallback_used"},
        "usage_records": {"is_billable"},
        "team_guardrails": {
            "is_pii_redaction_enabled",
            "is_phone_redaction_enabled",
            "is_email_redaction_enabled",
            "is_aadhaar_redaction_enabled",
            "is_pan_redaction_enabled",
            "is_blocked_topics_enabled",
            "is_json_validation_enabled",
            "is_repair_retry_enabled",
        },
    }
    for table_name, columns in expected.items():
        table = Base.metadata.tables[table_name]
        for column in columns:
            assert column in table.c


def test_provider_rate_limits_include_daily_request_cap() -> None:
    columns = set(ProviderRateLimit.__table__.c.keys())
    assert "requests_per_minute" in columns
    assert "requests_per_day" in columns
    assert "tokens_per_minute" in columns


def test_usage_records_store_thinking_tokens() -> None:
    usage_columns = set(UsageRecord.__table__.c.keys())
    attempt_columns = set(ProviderAttempt.__table__.c.keys())
    assert "thinking_tokens" in usage_columns
    assert "thinking_tokens" in attempt_columns
    assert "input_tokens" in usage_columns
    assert "output_tokens" in usage_columns

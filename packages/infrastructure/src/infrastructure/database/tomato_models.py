"""Tomato gateway ORM models. Team-scoped tables use ``team_id`` as the tenant key."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB, TIMESTAMP, UUID, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.database.models import Base
from infrastructure.database.pgvector_type import Vector

EMBEDDING_DIMENSIONS = 3072
EMBEDDING_MODEL_NAME = "gemini-embedding-2"

_UUID = UUID(as_uuid=True)
_TS = TIMESTAMP(timezone=True)
_EMPTY_JSON = text("'{}'::jsonb")


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_teams_slug"),
        CheckConstraint(
            "status IN ('active', 'suspended', 'disabled')",
            name="ck_teams_status",
        ),
        ForeignKeyConstraint(
            ["default_routing_policy_id"],
            ["routing_policies.id"],
            name="fk_teams_routing_policies",
            ondelete="SET NULL",
            use_alter=True,
        ),
        Index("ix_teams_status", "status"),
        Index("ix_teams_default_routing_policy_id", "default_routing_policy_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    default_routing_policy_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ApiKey(Base):
    __tablename__ = "api_keys"
    __table_args__ = (
        UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
        CheckConstraint(
            "status IN ('active', 'revoked', 'expired')",
            name="ck_api_keys_status",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_api_keys_teams", ondelete="RESTRICT"
        ),
        Index("ix_api_keys_team_id_status", "team_id", "status"),
        Index("ix_api_keys_key_prefix", "key_prefix"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    key_prefix: Mapped[str] = mapped_column(Text, nullable=False)
    key_hash: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    expires_at: Mapped[datetime | None] = mapped_column(_TS, nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(_TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    revoked_at: Mapped[datetime | None] = mapped_column(_TS, nullable=True)


class Provider(Base):
    __tablename__ = "providers"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_providers_slug"),
        CheckConstraint(
            "status IN ('active', 'inactive', 'disabled')",
            name="ck_providers_status",
        ),
        Index("ix_providers_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    credential_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ProviderModel(Base):
    __tablename__ = "models"
    __table_args__ = (
        UniqueConstraint("provider_id", "model_name", name="uq_models_provider_model_name"),
        CheckConstraint(
            "status IN ('active', 'inactive', 'disabled')",
            name="ck_models_status",
        ),
        CheckConstraint(
            "context_window IS NULL OR context_window > 0",
            name="ck_models_context_window",
        ),
        ForeignKeyConstraint(
            ["provider_id"], ["providers.id"], name="fk_models_providers", ondelete="RESTRICT"
        ),
        Index("ix_models_provider_id_status", "provider_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_name: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    context_window: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_streaming_supported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_tools_supported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_json_mode_supported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_embeddings_supported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    record_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=_EMPTY_JSON
    )
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ModelPricing(Base):
    __tablename__ = "model_pricing"
    __table_args__ = (
        CheckConstraint("input_price_per_million >= 0", name="ck_model_pricing_input_price"),
        CheckConstraint("output_price_per_million >= 0", name="ck_model_pricing_output_price"),
        CheckConstraint(
            "effective_to IS NULL OR effective_to > effective_from",
            name="ck_model_pricing_effective_range",
        ),
        ForeignKeyConstraint(
            ["model_id"], ["models.id"], name="fk_model_pricing_models", ondelete="RESTRICT"
        ),
        ExcludeConstraint(
            ("model_id", "="),
            ("currency", "="),
            (
                text(
                    "tstzrange(effective_from, COALESCE(effective_to, 'infinity'::timestamptz), '[)')"
                ),
                "&&",
            ),
            name="excl_model_pricing_no_overlap",
            using="gist",
        ),
        Index("ix_model_pricing_model_id_effective_from", "model_id", "effective_from"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    model_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    input_price_per_million: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    output_price_per_million: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    effective_from: Mapped[datetime] = mapped_column(_TS, nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(_TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class RoutingPolicy(Base):
    __tablename__ = "routing_policies"
    __table_args__ = (
        CheckConstraint(
            "strategy IN ('cheapest', 'fastest', 'best_quality')",
            name="ck_routing_policies_strategy",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive')",
            name="ck_routing_policies_status",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_routing_policies_teams", ondelete="RESTRICT"
        ),
        Index("ix_routing_policies_team_id_status", "team_id", "status"),
        Index(
            "uq_routing_policies_one_active_default",
            "team_id",
            unique=True,
            postgresql_where=text("is_default IS TRUE AND status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    strategy: Mapped[str] = mapped_column(Text, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=_EMPTY_JSON)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class RoutingPolicyModel(Base):
    __tablename__ = "routing_policy_models"
    __table_args__ = (
        UniqueConstraint(
            "routing_policy_id", "model_id", name="uq_routing_policy_models_policy_model"
        ),
        CheckConstraint("priority > 0", name="ck_routing_policy_models_priority"),
        ForeignKeyConstraint(
            ["routing_policy_id"],
            ["routing_policies.id"],
            name="fk_routing_policy_models_routing_policies",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_id"],
            ["models.id"],
            name="fk_routing_policy_models_models",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_routing_policy_models_policy_enabled_priority",
            "routing_policy_id",
            "is_enabled",
            "priority",
        ),
        Index("ix_routing_policy_models_model_id", "model_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    routing_policy_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class TeamBudget(Base):
    __tablename__ = "team_budgets"
    __table_args__ = (
        CheckConstraint(
            "period_type IN ('daily', 'monthly', 'custom')",
            name="ck_team_budgets_period_type",
        ),
        CheckConstraint(
            "enforcement_type IN ('hard', 'soft')",
            name="ck_team_budgets_enforcement_type",
        ),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_team_budgets_status"),
        CheckConstraint(
            "budget_amount IS NULL OR budget_amount >= 0",
            name="ck_team_budgets_budget_amount",
        ),
        CheckConstraint(
            "token_limit IS NULL OR token_limit >= 0",
            name="ck_team_budgets_token_limit",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date > start_date",
            name="ck_team_budgets_date_range",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_team_budgets_teams", ondelete="RESTRICT"
        ),
        Index(
            "ix_team_budgets_team_status_dates",
            "team_id",
            "status",
            "start_date",
            "end_date",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    budget_name: Mapped[str] = mapped_column(Text, nullable=False)
    period_type: Mapped[str] = mapped_column(Text, nullable=False)
    budget_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    currency: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'INR'"))
    token_limit: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    enforcement_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class TeamRateLimit(Base):
    __tablename__ = "team_rate_limits"
    __table_args__ = (
        CheckConstraint(
            "requests_per_minute IS NULL OR requests_per_minute > 0",
            name="ck_team_rate_limits_rpm",
        ),
        CheckConstraint(
            "tokens_per_minute IS NULL OR tokens_per_minute > 0",
            name="ck_team_rate_limits_tpm",
        ),
        CheckConstraint(
            "max_concurrent_requests IS NULL OR max_concurrent_requests > 0",
            name="ck_team_rate_limits_concurrency",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_team_rate_limits_teams", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["api_key_id"],
            ["api_keys.id"],
            name="fk_team_rate_limits_api_keys",
            ondelete="RESTRICT",
        ),
        Index("ix_team_rate_limits_team_id_api_key_id", "team_id", "api_key_id"),
        Index(
            "uq_team_rate_limits_team_wide",
            "team_id",
            unique=True,
            postgresql_where=text("api_key_id IS NULL"),
        ),
        Index(
            "uq_team_rate_limits_api_key",
            "api_key_id",
            unique=True,
            postgresql_where=text("api_key_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    api_key_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    requests_per_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_per_minute: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    max_concurrent_requests: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ProviderRateLimit(Base):
    __tablename__ = "provider_rate_limits"
    __table_args__ = (
        CheckConstraint(
            "requests_per_minute IS NULL OR requests_per_minute > 0",
            name="ck_provider_rate_limits_rpm",
        ),
        CheckConstraint(
            "requests_per_day IS NULL OR requests_per_day > 0",
            name="ck_provider_rate_limits_rpd",
        ),
        CheckConstraint(
            "tokens_per_minute IS NULL OR tokens_per_minute > 0",
            name="ck_provider_rate_limits_tpm",
        ),
        CheckConstraint(
            "max_concurrent_requests IS NULL OR max_concurrent_requests > 0",
            name="ck_provider_rate_limits_concurrency",
        ),
        CheckConstraint(
            "configuration_source IN ('manual', 'provider_reported')",
            name="ck_provider_rate_limits_source",
        ),
        ForeignKeyConstraint(
            ["provider_id"],
            ["providers.id"],
            name="fk_provider_rate_limits_providers",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_id"],
            ["models.id"],
            name="fk_provider_rate_limits_models",
            ondelete="RESTRICT",
        ),
        Index("ix_provider_rate_limits_provider_id_model_id", "provider_id", "model_id"),
        Index(
            "uq_provider_rate_limits_provider_wide",
            "provider_id",
            unique=True,
            postgresql_where=text("model_id IS NULL"),
        ),
        Index(
            "uq_provider_rate_limits_provider_model",
            "provider_id",
            "model_id",
            unique=True,
            postgresql_where=text("model_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    requests_per_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requests_per_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_per_minute: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    max_concurrent_requests: Mapped[int | None] = mapped_column(Integer, nullable=True)
    configuration_source: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class TeamGuardrail(Base):
    __tablename__ = "team_guardrails"
    __table_args__ = (
        UniqueConstraint("team_id", name="uq_team_guardrails_team_id"),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_team_guardrails_teams", ondelete="RESTRICT"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    is_pii_redaction_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    is_phone_redaction_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    is_email_redaction_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    is_aadhaar_redaction_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    is_pan_redaction_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    is_blocked_topics_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_json_validation_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_repair_retry_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=_EMPTY_JSON)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class BlockedTopic(Base):
    __tablename__ = "blocked_topics"
    __table_args__ = (
        CheckConstraint(
            "rule_type IN ('keyword', 'phrase', 'classifier_category')",
            name="ck_blocked_topics_rule_type",
        ),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_blocked_topics_status"),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_blocked_topics_teams", ondelete="RESTRICT"
        ),
        Index("ix_blocked_topics_team_id_status", "team_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=_EMPTY_JSON)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class Prompt(Base):
    __tablename__ = "prompts"
    __table_args__ = (
        UniqueConstraint("team_id", "slug", name="uq_prompts_team_slug"),
        CheckConstraint(
            "status IN ('active', 'inactive', 'archived')",
            name="ck_prompts_status",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_prompts_teams", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["active_version_id"],
            ["prompt_versions.id"],
            name="fk_prompts_prompt_versions",
            ondelete="SET NULL",
            use_alter=True,
        ),
        Index("ix_prompts_team_id_status", "team_id", "status"),
        Index("ix_prompts_active_version_id", "active_version_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    active_version_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class PromptVersion(Base):
    __tablename__ = "prompt_versions"
    __table_args__ = (
        UniqueConstraint("prompt_id", "version_number", name="uq_prompt_versions_prompt_version"),
        CheckConstraint("version_number > 0", name="ck_prompt_versions_version_number"),
        CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name="ck_prompt_versions_status",
        ),
        ForeignKeyConstraint(
            ["prompt_id"],
            ["prompts.id"],
            name="fk_prompt_versions_prompts",
            ondelete="RESTRICT",
        ),
        Index("ix_prompt_versions_prompt_id_status", "prompt_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    prompt_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    variables: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=_EMPTY_JSON)
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=_EMPTY_JSON)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'draft'"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class EvalDataset(Base):
    __tablename__ = "eval_datasets"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="ck_eval_datasets_status"),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_eval_datasets_teams", ondelete="RESTRICT"
        ),
        Index("ix_eval_datasets_team_id_status", "team_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class EvalCase(Base):
    __tablename__ = "eval_cases"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id"],
            ["eval_datasets.id"],
            name="fk_eval_cases_eval_datasets",
            ondelete="RESTRICT",
        ),
        Index("ix_eval_cases_dataset_id", "dataset_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    input_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    expected_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    evaluation_criteria: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default=_EMPTY_JSON
    )
    record_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=_EMPTY_JSON
    )
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class EvalRun(Base):
    __tablename__ = "eval_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_eval_runs_status",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_eval_runs_teams", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["eval_datasets.id"],
            name="fk_eval_runs_eval_datasets",
            ondelete="RESTRICT",
        ),
        Index("ix_eval_runs_team_id_created_at", "team_id", "created_at"),
        Index("ix_eval_runs_dataset_id", "dataset_id"),
        Index("ix_eval_runs_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    dataset_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'queued'"))
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=_EMPTY_JSON)
    started_at: Mapped[datetime | None] = mapped_column(_TS, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(_TS, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class EvalResult(Base):
    __tablename__ = "eval_results"
    __table_args__ = (
        UniqueConstraint(
            "eval_run_id",
            "eval_case_id",
            "model_id",
            "prompt_version_id",
            name="uq_eval_results_run_case_model_prompt",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            "status IN ('success', 'failed', 'skipped')",
            name="ck_eval_results_status",
        ),
        ForeignKeyConstraint(
            ["eval_run_id"],
            ["eval_runs.id"],
            name="fk_eval_results_eval_runs",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["eval_case_id"],
            ["eval_cases.id"],
            name="fk_eval_results_eval_cases",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_id"], ["models.id"], name="fk_eval_results_models", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["prompt_version_id"],
            ["prompt_versions.id"],
            name="fk_eval_results_prompt_versions",
            ondelete="RESTRICT",
        ),
        Index("ix_eval_results_eval_run_id_status", "eval_run_id", "status"),
        Index("ix_eval_results_eval_case_id", "eval_case_id"),
        Index("ix_eval_results_model_id", "model_id"),
        Index("ix_eval_results_prompt_version_id", "prompt_version_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    eval_run_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    eval_case_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    prompt_version_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    actual_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    accuracy_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    cost_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    currency: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation_metrics: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default=_EMPTY_JSON
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class RequestTrace(Base):
    __tablename__ = "request_traces"
    __table_args__ = (
        UniqueConstraint("request_id", name="uq_request_traces_request_id"),
        CheckConstraint(
            "request_status IN ('success', 'failed', 'partial')",
            name="ck_request_traces_status",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_request_traces_teams", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["api_key_id"],
            ["api_keys.id"],
            name="fk_request_traces_api_keys",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["selected_model_id"],
            ["models.id"],
            name="fk_request_traces_models",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["routing_policy_id"],
            ["routing_policies.id"],
            name="fk_request_traces_routing_policies",
            ondelete="RESTRICT",
        ),
        Index("ix_request_traces_created_at", "created_at"),
        Index("ix_request_traces_team_id_created_at", "team_id", "created_at"),
        Index("ix_request_traces_status_created_at", "request_status", "created_at"),
        Index("ix_request_traces_selected_model_id_created_at", "selected_model_id", "created_at"),
        Index("ix_request_traces_latency_created_at", "total_latency_ms", "created_at"),
        Index("ix_request_traces_api_key_id", "api_key_id"),
        Index("ix_request_traces_routing_policy_id", "routing_policy_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    request_id: Mapped[str] = mapped_column(Text, nullable=False)
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    api_key_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    requested_model: Mapped[str] = mapped_column(Text, nullable=False)
    selected_model_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    routing_policy_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    request_status: Mapped[str] = mapped_column(Text, nullable=False)
    is_streaming: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_fallback_used: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    total_latency_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    time_to_first_token_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    record_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=_EMPTY_JSON
    )
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ProviderAttempt(Base):
    __tablename__ = "provider_attempts"
    __table_args__ = (
        UniqueConstraint("trace_id", "attempt_number", name="uq_provider_attempts_trace_attempt"),
        CheckConstraint("attempt_number > 0", name="ck_provider_attempts_attempt_number"),
        CheckConstraint(
            "attempt_type IN ('primary', 'retry', 'fallback')",
            name="ck_provider_attempts_attempt_type",
        ),
        CheckConstraint(
            "status IN ('success', 'failed', 'timeout', 'cancelled')",
            name="ck_provider_attempts_status",
        ),
        ForeignKeyConstraint(
            ["trace_id"],
            ["request_traces.id"],
            name="fk_provider_attempts_request_traces",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["provider_id"],
            ["providers.id"],
            name="fk_provider_attempts_providers",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_id"],
            ["models.id"],
            name="fk_provider_attempts_models",
            ondelete="RESTRICT",
        ),
        Index("ix_provider_attempts_trace_id", "trace_id"),
        Index("ix_provider_attempts_provider_id_started_at", "provider_id", "started_at"),
        Index("ix_provider_attempts_model_id", "model_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    trace_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    provider_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    thinking_tokens: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(_TS, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(_TS, nullable=True)
    record_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=_EMPTY_JSON
    )


class UsageRecord(Base):
    __tablename__ = "usage_records"
    __table_args__ = (
        UniqueConstraint("provider_attempt_id", name="uq_usage_records_provider_attempt_id"),
        CheckConstraint("input_tokens >= 0", name="ck_usage_records_input_tokens"),
        CheckConstraint("output_tokens >= 0", name="ck_usage_records_output_tokens"),
        CheckConstraint("thinking_tokens >= 0", name="ck_usage_records_thinking_tokens"),
        CheckConstraint("total_tokens >= 0", name="ck_usage_records_total_tokens"),
        CheckConstraint("input_cost >= 0", name="ck_usage_records_input_cost"),
        CheckConstraint("output_cost >= 0", name="ck_usage_records_output_cost"),
        CheckConstraint("total_cost >= 0", name="ck_usage_records_total_cost"),
        CheckConstraint(
            "usage_source IN ('provider_reported', 'estimated')",
            name="ck_usage_records_usage_source",
        ),
        ForeignKeyConstraint(
            ["trace_id"],
            ["request_traces.id"],
            name="fk_usage_records_request_traces",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["provider_attempt_id"],
            ["provider_attempts.id"],
            name="fk_usage_records_provider_attempts",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_usage_records_teams", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["model_id"], ["models.id"], name="fk_usage_records_models", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["model_pricing_id"],
            ["model_pricing.id"],
            name="fk_usage_records_model_pricing",
            ondelete="RESTRICT",
        ),
        Index("ix_usage_records_team_id_created_at", "team_id", "created_at"),
        Index("ix_usage_records_created_at", "created_at"),
        Index("ix_usage_records_model_id_created_at", "model_id", "created_at"),
        Index("ix_usage_records_trace_id", "trace_id"),
        Index("ix_usage_records_model_pricing_id", "model_pricing_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    trace_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    provider_attempt_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_pricing_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    input_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False)
    output_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False)
    thinking_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=text("0"))
    total_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False)
    input_cost: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    output_cost: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    exchange_rate_to_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    total_cost_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    is_billable: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    usage_source: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class SemanticCacheEntry(Base):
    __tablename__ = "semantic_cache"
    __table_args__ = (
        UniqueConstraint("team_id", "cache_key", name="uq_semantic_cache_team_cache_key"),
        CheckConstraint(
            "similarity_threshold >= 0 AND similarity_threshold <= 1",
            name="ck_semantic_cache_similarity_threshold",
        ),
        CheckConstraint("hit_count >= 0", name="ck_semantic_cache_hit_count"),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_semantic_cache_teams", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["provider_model_id"],
            ["models.id"],
            name="fk_semantic_cache_models",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["prompt_version_id"],
            ["prompt_versions.id"],
            name="fk_semantic_cache_prompt_versions",
            ondelete="RESTRICT",
        ),
        Index("ix_semantic_cache_team_id_expires_at", "team_id", "expires_at"),
        Index(
            "ix_semantic_cache_team_requested_model_expires",
            "team_id",
            "requested_model",
            "expires_at",
        ),
        Index("ix_semantic_cache_provider_model_id", "provider_model_id"),
        Index("ix_semantic_cache_prompt_version_id", "prompt_version_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    cache_key: Mapped[str] = mapped_column(Text, nullable=False)
    request_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS), nullable=False)
    embedding_model: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text(f"'{EMBEDDING_MODEL_NAME}'")
    )
    source_text_hash: Mapped[str] = mapped_column(Text, nullable=False)
    provider_model_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    prompt_version_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    requested_model: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    response_format_digest: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("''")
    )
    response_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    similarity_threshold: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    hit_count: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(_TS, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('system', 'public_admin', 'service')",
            name="ck_audit_logs_actor_type",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_audit_logs_teams", ondelete="RESTRICT"
        ),
        Index("ix_audit_logs_team_id_created_at", "team_id", "created_at"),
        Index("ix_audit_logs_entity_type_entity_id", "entity_type", "entity_id"),
        Index("ix_audit_logs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    actor_type: Mapped[str] = mapped_column(Text, nullable=False)
    actor_identifier: Mapped[str | None] = mapped_column(Text, nullable=True)
    team_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    old_values: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    new_values: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ProviderResilienceConfig(Base):
    __tablename__ = "provider_resilience_configs"
    __table_args__ = (
        CheckConstraint("timeout_ms > 0", name="ck_provider_resilience_configs_timeout"),
        CheckConstraint("max_retries >= 0", name="ck_provider_resilience_configs_retries"),
        CheckConstraint("initial_backoff_ms > 0", name="ck_provider_resilience_configs_initial_backoff"),
        CheckConstraint("max_backoff_ms > 0", name="ck_provider_resilience_configs_max_backoff"),
        CheckConstraint(
            "max_backoff_ms >= initial_backoff_ms",
            name="ck_provider_resilience_configs_backoff_order",
        ),
        CheckConstraint("failure_threshold > 0", name="ck_provider_resilience_configs_failures"),
        CheckConstraint(
            "open_duration_seconds > 0",
            name="ck_provider_resilience_configs_open_duration",
        ),
        CheckConstraint(
            "half_open_max_calls > 0",
            name="ck_provider_resilience_configs_half_open",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive')",
            name="ck_provider_resilience_configs_status",
        ),
        ForeignKeyConstraint(
            ["provider_id"],
            ["providers.id"],
            name="fk_provider_resilience_configs_providers",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_id"],
            ["models.id"],
            name="fk_provider_resilience_configs_models",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_provider_resilience_configs_provider_wide",
            "provider_id",
            unique=True,
            postgresql_where=text("model_id IS NULL"),
        ),
        Index(
            "uq_provider_resilience_configs_provider_model",
            "provider_id",
            "model_id",
            unique=True,
            postgresql_where=text("model_id IS NOT NULL"),
        ),
        Index("ix_provider_resilience_configs_model_id", "model_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    model_id: Mapped[uuid.UUID | None] = mapped_column(_UUID, nullable=True)
    timeout_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False)
    initial_backoff_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    max_backoff_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    failure_threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    open_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    half_open_max_calls: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


class ShadowComparison(Base):
    __tablename__ = "shadow_comparisons"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'completed', 'failed')",
            name="ck_shadow_comparisons_status",
        ),
        ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_shadow_comparisons_teams", ondelete="RESTRICT"
        ),
        Index("ix_shadow_comparisons_team_id_created_at", "team_id", "created_at"),
        Index("ix_shadow_comparisons_request_id", "request_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        _UUID, primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    team_id: Mapped[uuid.UUID] = mapped_column(_UUID, nullable=False)
    request_id: Mapped[str] = mapped_column(Text, nullable=False)
    live_model: Mapped[str] = mapped_column(Text, nullable=False)
    candidate_model: Mapped[str] = mapped_column(Text, nullable=False)
    live_latency_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    candidate_latency_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    live_cost_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    candidate_cost_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    outputs_match: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'queued'"))
    record_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=_EMPTY_JSON
    )
    created_at: Mapped[datetime] = mapped_column(_TS, nullable=False, server_default=text("now()"))


TOMATO_TABLE_NAMES = (
    "teams",
    "api_keys",
    "providers",
    "models",
    "model_pricing",
    "routing_policies",
    "routing_policy_models",
    "team_budgets",
    "team_rate_limits",
    "provider_rate_limits",
    "team_guardrails",
    "blocked_topics",
    "prompts",
    "prompt_versions",
    "eval_datasets",
    "eval_cases",
    "eval_runs",
    "eval_results",
    "request_traces",
    "provider_attempts",
    "usage_records",
    "semantic_cache",
    "audit_logs",
    "provider_resilience_configs",
    "shadow_comparisons",
)

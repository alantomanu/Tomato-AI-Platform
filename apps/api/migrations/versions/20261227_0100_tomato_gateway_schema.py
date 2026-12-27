"""Create Tomato gateway schema and drop unused login/email sample tables.

Revision ID: tomato001_schema
Revises: fsdp004_ml_device_fingerprint
Create Date: 2026-12-27

Adds the 24 Tomato tables. Semantic-cache embeddings are ``vector(3072)`` for
``gemini-embedding-2``. Vector indexes are deferred until cache volume justifies
the RAM cost.

Dropped sample tables (login/email leftovers) are not restored on downgrade.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "tomato001_schema"
down_revision: str | None = "fsdp004_ml_device_fingerprint"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_GEMINI_PROVIDER_ID = "a1000000-0000-4000-8000-000000000001"
_GROQ_PROVIDER_ID = "a1000000-0000-4000-8000-000000000002"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.execute(
        """
        CREATE TABLE providers (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name TEXT NOT NULL,
            slug TEXT NOT NULL,
            base_url TEXT,
            credential_ref TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_providers_slug UNIQUE (slug),
            CONSTRAINT ck_providers_status CHECK (status IN ('active', 'inactive', 'disabled'))
        )
        """
    )
    op.execute("CREATE INDEX ix_providers_status ON providers (status)")

    op.execute(
        """
        CREATE TABLE models (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            provider_id UUID NOT NULL,
            model_name TEXT NOT NULL,
            display_name TEXT NOT NULL,
            context_window INTEGER,
            is_streaming_supported BOOLEAN NOT NULL DEFAULT false,
            is_tools_supported BOOLEAN NOT NULL DEFAULT false,
            is_json_mode_supported BOOLEAN NOT NULL DEFAULT false,
            is_embeddings_supported BOOLEAN NOT NULL DEFAULT false,
            status TEXT NOT NULL DEFAULT 'active',
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_models_provider_model_name UNIQUE (provider_id, model_name),
            CONSTRAINT ck_models_status CHECK (status IN ('active', 'inactive', 'disabled')),
            CONSTRAINT ck_models_context_window CHECK (context_window IS NULL OR context_window > 0),
            CONSTRAINT fk_models_providers FOREIGN KEY (provider_id) REFERENCES providers (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_models_provider_id_status ON models (provider_id, status)")

    op.execute(
        """
        CREATE TABLE model_pricing (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            model_id UUID NOT NULL,
            input_price_per_million NUMERIC(18, 8) NOT NULL,
            output_price_per_million NUMERIC(18, 8) NOT NULL,
            currency TEXT NOT NULL,
            effective_from TIMESTAMPTZ NOT NULL,
            effective_to TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_model_pricing_input_price CHECK (input_price_per_million >= 0),
            CONSTRAINT ck_model_pricing_output_price CHECK (output_price_per_million >= 0),
            CONSTRAINT ck_model_pricing_effective_range CHECK (
                effective_to IS NULL OR effective_to > effective_from
            ),
            CONSTRAINT fk_model_pricing_models FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT,
            CONSTRAINT excl_model_pricing_no_overlap EXCLUDE USING gist (
                model_id WITH =,
                currency WITH =,
                tstzrange(effective_from, COALESCE(effective_to, 'infinity'::timestamptz), '[)') WITH &&
            )
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_model_pricing_model_id_effective_from ON model_pricing (model_id, effective_from DESC)"
    )

    op.execute(
        """
        CREATE TABLE teams (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name TEXT NOT NULL,
            slug TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            default_routing_policy_id UUID,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_teams_slug UNIQUE (slug),
            CONSTRAINT ck_teams_status CHECK (status IN ('active', 'suspended', 'disabled'))
        )
        """
    )
    op.execute("CREATE INDEX ix_teams_status ON teams (status)")

    op.execute(
        """
        CREATE TABLE api_keys (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            name TEXT NOT NULL,
            key_prefix TEXT NOT NULL,
            key_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            expires_at TIMESTAMPTZ,
            last_used_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            revoked_at TIMESTAMPTZ,
            CONSTRAINT uq_api_keys_key_hash UNIQUE (key_hash),
            CONSTRAINT ck_api_keys_status CHECK (status IN ('active', 'revoked', 'expired')),
            CONSTRAINT fk_api_keys_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_api_keys_team_id_status ON api_keys (team_id, status)")
    op.execute("CREATE INDEX ix_api_keys_key_prefix ON api_keys (key_prefix)")

    op.execute(
        """
        CREATE TABLE routing_policies (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            name TEXT NOT NULL,
            strategy TEXT NOT NULL,
            is_default BOOLEAN NOT NULL DEFAULT false,
            status TEXT NOT NULL DEFAULT 'active',
            configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_routing_policies_strategy CHECK (
                strategy IN ('cheapest', 'fastest', 'best_quality')
            ),
            CONSTRAINT ck_routing_policies_status CHECK (status IN ('active', 'inactive')),
            CONSTRAINT fk_routing_policies_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_routing_policies_team_id_status ON routing_policies (team_id, status)")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_routing_policies_one_active_default
        ON routing_policies (team_id)
        WHERE is_default IS TRUE AND status = 'active'
        """
    )
    op.execute(
        """
        ALTER TABLE teams
        ADD CONSTRAINT fk_teams_routing_policies
        FOREIGN KEY (default_routing_policy_id) REFERENCES routing_policies (id) ON DELETE SET NULL
        """
    )
    op.execute(
        "CREATE INDEX ix_teams_default_routing_policy_id ON teams (default_routing_policy_id)"
    )

    op.execute(
        """
        CREATE TABLE routing_policy_models (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            routing_policy_id UUID NOT NULL,
            model_id UUID NOT NULL,
            priority INTEGER NOT NULL,
            is_enabled BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_routing_policy_models_policy_model UNIQUE (routing_policy_id, model_id),
            CONSTRAINT ck_routing_policy_models_priority CHECK (priority > 0),
            CONSTRAINT fk_routing_policy_models_routing_policies
                FOREIGN KEY (routing_policy_id) REFERENCES routing_policies (id) ON DELETE RESTRICT,
            CONSTRAINT fk_routing_policy_models_models
                FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_routing_policy_models_policy_enabled_priority
        ON routing_policy_models (routing_policy_id, is_enabled, priority)
        """
    )
    op.execute("CREATE INDEX ix_routing_policy_models_model_id ON routing_policy_models (model_id)")

    op.execute(
        """
        CREATE TABLE team_budgets (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            budget_name TEXT NOT NULL,
            period_type TEXT NOT NULL,
            budget_amount NUMERIC(18, 4),
            currency TEXT NOT NULL DEFAULT 'INR',
            token_limit BIGINT,
            start_date DATE NOT NULL,
            end_date DATE,
            enforcement_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_team_budgets_period_type CHECK (period_type IN ('daily', 'monthly', 'custom')),
            CONSTRAINT ck_team_budgets_enforcement_type CHECK (enforcement_type IN ('hard', 'soft')),
            CONSTRAINT ck_team_budgets_status CHECK (status IN ('active', 'inactive')),
            CONSTRAINT ck_team_budgets_budget_amount CHECK (budget_amount IS NULL OR budget_amount >= 0),
            CONSTRAINT ck_team_budgets_token_limit CHECK (token_limit IS NULL OR token_limit >= 0),
            CONSTRAINT ck_team_budgets_date_range CHECK (end_date IS NULL OR end_date > start_date),
            CONSTRAINT fk_team_budgets_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_team_budgets_team_status_dates
        ON team_budgets (team_id, status, start_date, end_date)
        """
    )

    op.execute(
        """
        CREATE TABLE team_rate_limits (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            api_key_id UUID,
            requests_per_minute INTEGER,
            tokens_per_minute BIGINT,
            max_concurrent_requests INTEGER,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_team_rate_limits_rpm CHECK (
                requests_per_minute IS NULL OR requests_per_minute > 0
            ),
            CONSTRAINT ck_team_rate_limits_tpm CHECK (
                tokens_per_minute IS NULL OR tokens_per_minute > 0
            ),
            CONSTRAINT ck_team_rate_limits_concurrency CHECK (
                max_concurrent_requests IS NULL OR max_concurrent_requests > 0
            ),
            CONSTRAINT fk_team_rate_limits_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT,
            CONSTRAINT fk_team_rate_limits_api_keys FOREIGN KEY (api_key_id) REFERENCES api_keys (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_team_rate_limits_team_id_api_key_id ON team_rate_limits (team_id, api_key_id)"
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_team_rate_limits_team_wide
        ON team_rate_limits (team_id)
        WHERE api_key_id IS NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_team_rate_limits_api_key
        ON team_rate_limits (api_key_id)
        WHERE api_key_id IS NOT NULL
        """
    )

    op.execute(
        """
        CREATE TABLE provider_rate_limits (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            provider_id UUID NOT NULL,
            model_id UUID,
            requests_per_minute INTEGER,
            tokens_per_minute BIGINT,
            max_concurrent_requests INTEGER,
            configuration_source TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_provider_rate_limits_rpm CHECK (
                requests_per_minute IS NULL OR requests_per_minute > 0
            ),
            CONSTRAINT ck_provider_rate_limits_tpm CHECK (
                tokens_per_minute IS NULL OR tokens_per_minute > 0
            ),
            CONSTRAINT ck_provider_rate_limits_concurrency CHECK (
                max_concurrent_requests IS NULL OR max_concurrent_requests > 0
            ),
            CONSTRAINT ck_provider_rate_limits_source CHECK (
                configuration_source IN ('manual', 'provider_reported')
            ),
            CONSTRAINT fk_provider_rate_limits_providers
                FOREIGN KEY (provider_id) REFERENCES providers (id) ON DELETE RESTRICT,
            CONSTRAINT fk_provider_rate_limits_models
                FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_provider_rate_limits_provider_id_model_id
        ON provider_rate_limits (provider_id, model_id)
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_provider_rate_limits_provider_wide
        ON provider_rate_limits (provider_id)
        WHERE model_id IS NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_provider_rate_limits_provider_model
        ON provider_rate_limits (provider_id, model_id)
        WHERE model_id IS NOT NULL
        """
    )

    op.execute(
        """
        CREATE TABLE team_guardrails (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            is_pii_redaction_enabled BOOLEAN NOT NULL DEFAULT true,
            is_phone_redaction_enabled BOOLEAN NOT NULL DEFAULT true,
            is_email_redaction_enabled BOOLEAN NOT NULL DEFAULT true,
            is_aadhaar_redaction_enabled BOOLEAN NOT NULL DEFAULT true,
            is_pan_redaction_enabled BOOLEAN NOT NULL DEFAULT true,
            is_blocked_topics_enabled BOOLEAN NOT NULL DEFAULT false,
            is_json_validation_enabled BOOLEAN NOT NULL DEFAULT false,
            is_repair_retry_enabled BOOLEAN NOT NULL DEFAULT false,
            configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_team_guardrails_team_id UNIQUE (team_id),
            CONSTRAINT fk_team_guardrails_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )

    op.execute(
        """
        CREATE TABLE blocked_topics (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            topic TEXT NOT NULL,
            description TEXT,
            rule_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_blocked_topics_rule_type CHECK (
                rule_type IN ('keyword', 'phrase', 'classifier_category')
            ),
            CONSTRAINT ck_blocked_topics_status CHECK (status IN ('active', 'inactive')),
            CONSTRAINT fk_blocked_topics_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_blocked_topics_team_id_status ON blocked_topics (team_id, status)")

    op.execute(
        """
        CREATE TABLE prompts (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            name TEXT NOT NULL,
            slug TEXT NOT NULL,
            description TEXT,
            active_version_id UUID,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_prompts_team_slug UNIQUE (team_id, slug),
            CONSTRAINT ck_prompts_status CHECK (status IN ('active', 'inactive', 'archived')),
            CONSTRAINT fk_prompts_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_prompts_team_id_status ON prompts (team_id, status)")

    op.execute(
        """
        CREATE TABLE prompt_versions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            prompt_id UUID NOT NULL,
            version_number INTEGER NOT NULL,
            system_prompt TEXT,
            user_template TEXT,
            variables JSONB NOT NULL DEFAULT '{}'::jsonb,
            configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_prompt_versions_prompt_version UNIQUE (prompt_id, version_number),
            CONSTRAINT ck_prompt_versions_version_number CHECK (version_number > 0),
            CONSTRAINT ck_prompt_versions_status CHECK (status IN ('draft', 'published', 'archived')),
            CONSTRAINT fk_prompt_versions_prompts FOREIGN KEY (prompt_id) REFERENCES prompts (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_prompt_versions_prompt_id_status ON prompt_versions (prompt_id, status)"
    )
    op.execute(
        """
        ALTER TABLE prompts
        ADD CONSTRAINT fk_prompts_prompt_versions
        FOREIGN KEY (active_version_id) REFERENCES prompt_versions (id) ON DELETE SET NULL
        """
    )
    op.execute("CREATE INDEX ix_prompts_active_version_id ON prompts (active_version_id)")

    op.execute(
        """
        CREATE TABLE eval_datasets (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_eval_datasets_status CHECK (status IN ('active', 'archived')),
            CONSTRAINT fk_eval_datasets_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_eval_datasets_team_id_status ON eval_datasets (team_id, status)")

    op.execute(
        """
        CREATE TABLE eval_cases (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            dataset_id UUID NOT NULL,
            input_data JSONB NOT NULL,
            expected_output JSONB,
            evaluation_criteria JSONB NOT NULL DEFAULT '{}'::jsonb,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT fk_eval_cases_eval_datasets
                FOREIGN KEY (dataset_id) REFERENCES eval_datasets (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_eval_cases_dataset_id ON eval_cases (dataset_id)")

    op.execute(
        """
        CREATE TABLE eval_runs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            dataset_id UUID NOT NULL,
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
            started_at TIMESTAMPTZ,
            completed_at TIMESTAMPTZ,
            error_summary TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_eval_runs_status CHECK (
                status IN ('queued', 'running', 'completed', 'failed', 'cancelled')
            ),
            CONSTRAINT fk_eval_runs_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT,
            CONSTRAINT fk_eval_runs_eval_datasets
                FOREIGN KEY (dataset_id) REFERENCES eval_datasets (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_eval_runs_team_id_created_at ON eval_runs (team_id, created_at DESC)")
    op.execute("CREATE INDEX ix_eval_runs_dataset_id ON eval_runs (dataset_id)")
    op.execute("CREATE INDEX ix_eval_runs_status ON eval_runs (status)")

    op.execute(
        """
        CREATE TABLE eval_results (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            eval_run_id UUID NOT NULL,
            eval_case_id UUID NOT NULL,
            model_id UUID NOT NULL,
            prompt_version_id UUID,
            actual_output JSONB,
            accuracy_score NUMERIC(8, 4),
            latency_ms BIGINT,
            input_tokens BIGINT,
            output_tokens BIGINT,
            cost_amount NUMERIC(18, 8),
            currency TEXT,
            evaluation_metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
            status TEXT NOT NULL,
            error_message TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_eval_results_status CHECK (status IN ('success', 'failed', 'skipped')),
            CONSTRAINT fk_eval_results_eval_runs
                FOREIGN KEY (eval_run_id) REFERENCES eval_runs (id) ON DELETE RESTRICT,
            CONSTRAINT fk_eval_results_eval_cases
                FOREIGN KEY (eval_case_id) REFERENCES eval_cases (id) ON DELETE RESTRICT,
            CONSTRAINT fk_eval_results_models
                FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT,
            CONSTRAINT fk_eval_results_prompt_versions
                FOREIGN KEY (prompt_version_id) REFERENCES prompt_versions (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        ALTER TABLE eval_results
        ADD CONSTRAINT uq_eval_results_run_case_model_prompt
        UNIQUE NULLS NOT DISTINCT (eval_run_id, eval_case_id, model_id, prompt_version_id)
        """
    )
    op.execute("CREATE INDEX ix_eval_results_eval_run_id_status ON eval_results (eval_run_id, status)")
    op.execute("CREATE INDEX ix_eval_results_eval_case_id ON eval_results (eval_case_id)")
    op.execute("CREATE INDEX ix_eval_results_model_id ON eval_results (model_id)")
    op.execute("CREATE INDEX ix_eval_results_prompt_version_id ON eval_results (prompt_version_id)")

    op.execute(
        """
        CREATE TABLE request_traces (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            request_id TEXT NOT NULL,
            team_id UUID NOT NULL,
            api_key_id UUID,
            requested_model TEXT NOT NULL,
            selected_model_id UUID,
            routing_policy_id UUID,
            request_status TEXT NOT NULL,
            is_streaming BOOLEAN NOT NULL DEFAULT false,
            is_cache_hit BOOLEAN NOT NULL DEFAULT false,
            is_fallback_used BOOLEAN NOT NULL DEFAULT false,
            total_latency_ms BIGINT,
            time_to_first_token_ms BIGINT,
            error_code TEXT,
            error_message TEXT,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_request_traces_request_id UNIQUE (request_id),
            CONSTRAINT ck_request_traces_status CHECK (
                request_status IN ('success', 'failed', 'partial')
            ),
            CONSTRAINT fk_request_traces_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT,
            CONSTRAINT fk_request_traces_api_keys FOREIGN KEY (api_key_id) REFERENCES api_keys (id) ON DELETE RESTRICT,
            CONSTRAINT fk_request_traces_models
                FOREIGN KEY (selected_model_id) REFERENCES models (id) ON DELETE RESTRICT,
            CONSTRAINT fk_request_traces_routing_policies
                FOREIGN KEY (routing_policy_id) REFERENCES routing_policies (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_request_traces_team_id_created_at ON request_traces (team_id, created_at DESC)"
    )
    op.execute(
        """
        CREATE INDEX ix_request_traces_status_created_at
        ON request_traces (request_status, created_at DESC)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_request_traces_selected_model_id_created_at
        ON request_traces (selected_model_id, created_at DESC)
        """
    )
    op.execute("CREATE INDEX ix_request_traces_api_key_id ON request_traces (api_key_id)")
    op.execute("CREATE INDEX ix_request_traces_routing_policy_id ON request_traces (routing_policy_id)")

    op.execute(
        """
        CREATE TABLE provider_attempts (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            trace_id UUID NOT NULL,
            provider_id UUID NOT NULL,
            model_id UUID NOT NULL,
            attempt_number INTEGER NOT NULL,
            attempt_type TEXT NOT NULL,
            status TEXT NOT NULL,
            http_status_code INTEGER,
            latency_ms BIGINT,
            input_tokens BIGINT,
            output_tokens BIGINT,
            error_code TEXT,
            error_message TEXT,
            started_at TIMESTAMPTZ NOT NULL,
            completed_at TIMESTAMPTZ,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            CONSTRAINT uq_provider_attempts_trace_attempt UNIQUE (trace_id, attempt_number),
            CONSTRAINT ck_provider_attempts_attempt_number CHECK (attempt_number > 0),
            CONSTRAINT ck_provider_attempts_attempt_type CHECK (
                attempt_type IN ('primary', 'retry', 'fallback')
            ),
            CONSTRAINT ck_provider_attempts_status CHECK (
                status IN ('success', 'failed', 'timeout', 'cancelled')
            ),
            CONSTRAINT fk_provider_attempts_request_traces
                FOREIGN KEY (trace_id) REFERENCES request_traces (id) ON DELETE RESTRICT,
            CONSTRAINT fk_provider_attempts_providers
                FOREIGN KEY (provider_id) REFERENCES providers (id) ON DELETE RESTRICT,
            CONSTRAINT fk_provider_attempts_models
                FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_provider_attempts_trace_id ON provider_attempts (trace_id)")
    op.execute(
        """
        CREATE INDEX ix_provider_attempts_provider_id_started_at
        ON provider_attempts (provider_id, started_at DESC)
        """
    )
    op.execute("CREATE INDEX ix_provider_attempts_model_id ON provider_attempts (model_id)")

    op.execute(
        """
        CREATE TABLE usage_records (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            trace_id UUID NOT NULL,
            provider_attempt_id UUID NOT NULL,
            team_id UUID NOT NULL,
            model_id UUID NOT NULL,
            model_pricing_id UUID,
            input_tokens BIGINT NOT NULL,
            output_tokens BIGINT NOT NULL,
            total_tokens BIGINT NOT NULL,
            input_cost NUMERIC(18, 8) NOT NULL,
            output_cost NUMERIC(18, 8) NOT NULL,
            total_cost NUMERIC(18, 8) NOT NULL,
            currency TEXT NOT NULL,
            exchange_rate_to_inr NUMERIC(18, 8),
            total_cost_inr NUMERIC(18, 8),
            is_billable BOOLEAN NOT NULL DEFAULT true,
            usage_source TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_usage_records_provider_attempt_id UNIQUE (provider_attempt_id),
            CONSTRAINT ck_usage_records_input_tokens CHECK (input_tokens >= 0),
            CONSTRAINT ck_usage_records_output_tokens CHECK (output_tokens >= 0),
            CONSTRAINT ck_usage_records_total_tokens CHECK (total_tokens >= 0),
            CONSTRAINT ck_usage_records_input_cost CHECK (input_cost >= 0),
            CONSTRAINT ck_usage_records_output_cost CHECK (output_cost >= 0),
            CONSTRAINT ck_usage_records_total_cost CHECK (total_cost >= 0),
            CONSTRAINT ck_usage_records_usage_source CHECK (
                usage_source IN ('provider_reported', 'estimated')
            ),
            CONSTRAINT fk_usage_records_request_traces
                FOREIGN KEY (trace_id) REFERENCES request_traces (id) ON DELETE RESTRICT,
            CONSTRAINT fk_usage_records_provider_attempts
                FOREIGN KEY (provider_attempt_id) REFERENCES provider_attempts (id) ON DELETE RESTRICT,
            CONSTRAINT fk_usage_records_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT,
            CONSTRAINT fk_usage_records_models FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT,
            CONSTRAINT fk_usage_records_model_pricing
                FOREIGN KEY (model_pricing_id) REFERENCES model_pricing (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_usage_records_team_id_created_at ON usage_records (team_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX ix_usage_records_model_id_created_at ON usage_records (model_id, created_at DESC)"
    )
    op.execute("CREATE INDEX ix_usage_records_trace_id ON usage_records (trace_id)")
    op.execute("CREATE INDEX ix_usage_records_model_pricing_id ON usage_records (model_pricing_id)")

    op.execute(
        """
        CREATE TABLE semantic_cache (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            cache_key TEXT NOT NULL,
            request_text TEXT NOT NULL,
            embedding vector(3072) NOT NULL,
            embedding_model TEXT NOT NULL DEFAULT 'gemini-embedding-2',
            source_text_hash TEXT NOT NULL,
            provider_model_id UUID,
            prompt_version_id UUID,
            response_payload JSONB NOT NULL,
            similarity_threshold NUMERIC(5, 4) NOT NULL,
            hit_count BIGINT NOT NULL DEFAULT 0,
            expires_at TIMESTAMPTZ NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_semantic_cache_team_cache_key UNIQUE (team_id, cache_key),
            CONSTRAINT ck_semantic_cache_similarity_threshold CHECK (
                similarity_threshold >= 0 AND similarity_threshold <= 1
            ),
            CONSTRAINT ck_semantic_cache_hit_count CHECK (hit_count >= 0),
            CONSTRAINT fk_semantic_cache_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT,
            CONSTRAINT fk_semantic_cache_models
                FOREIGN KEY (provider_model_id) REFERENCES models (id) ON DELETE RESTRICT,
            CONSTRAINT fk_semantic_cache_prompt_versions
                FOREIGN KEY (prompt_version_id) REFERENCES prompt_versions (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_semantic_cache_team_id_expires_at ON semantic_cache (team_id, expires_at)"
    )
    op.execute("CREATE INDEX ix_semantic_cache_provider_model_id ON semantic_cache (provider_model_id)")
    op.execute("CREATE INDEX ix_semantic_cache_prompt_version_id ON semantic_cache (prompt_version_id)")

    op.execute(
        """
        CREATE TABLE audit_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            actor_type TEXT NOT NULL,
            actor_identifier TEXT,
            team_id UUID,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id UUID,
            old_values JSONB,
            new_values JSONB,
            ip_address INET,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_audit_logs_actor_type CHECK (
                actor_type IN ('system', 'public_admin', 'service')
            ),
            CONSTRAINT fk_audit_logs_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX ix_audit_logs_team_id_created_at ON audit_logs (team_id, created_at DESC)")
    op.execute(
        "CREATE INDEX ix_audit_logs_entity_type_entity_id ON audit_logs (entity_type, entity_id)"
    )
    op.execute("CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at DESC)")

    op.execute(
        """
        CREATE TABLE provider_resilience_configs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            provider_id UUID NOT NULL,
            model_id UUID,
            timeout_ms INTEGER NOT NULL,
            max_retries INTEGER NOT NULL,
            initial_backoff_ms INTEGER NOT NULL,
            max_backoff_ms INTEGER NOT NULL,
            failure_threshold INTEGER NOT NULL,
            open_duration_seconds INTEGER NOT NULL,
            half_open_max_calls INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_provider_resilience_configs_timeout CHECK (timeout_ms > 0),
            CONSTRAINT ck_provider_resilience_configs_retries CHECK (max_retries >= 0),
            CONSTRAINT ck_provider_resilience_configs_initial_backoff CHECK (initial_backoff_ms > 0),
            CONSTRAINT ck_provider_resilience_configs_max_backoff CHECK (max_backoff_ms > 0),
            CONSTRAINT ck_provider_resilience_configs_backoff_order CHECK (
                max_backoff_ms >= initial_backoff_ms
            ),
            CONSTRAINT ck_provider_resilience_configs_failures CHECK (failure_threshold > 0),
            CONSTRAINT ck_provider_resilience_configs_open_duration CHECK (open_duration_seconds > 0),
            CONSTRAINT ck_provider_resilience_configs_half_open CHECK (half_open_max_calls > 0),
            CONSTRAINT ck_provider_resilience_configs_status CHECK (status IN ('active', 'inactive')),
            CONSTRAINT fk_provider_resilience_configs_providers
                FOREIGN KEY (provider_id) REFERENCES providers (id) ON DELETE RESTRICT,
            CONSTRAINT fk_provider_resilience_configs_models
                FOREIGN KEY (model_id) REFERENCES models (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_provider_resilience_configs_provider_wide
        ON provider_resilience_configs (provider_id)
        WHERE model_id IS NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_provider_resilience_configs_provider_model
        ON provider_resilience_configs (provider_id, model_id)
        WHERE model_id IS NOT NULL
        """
    )
    op.execute(
        "CREATE INDEX ix_provider_resilience_configs_model_id ON provider_resilience_configs (model_id)"
    )

    op.execute(
        f"""
        INSERT INTO providers (id, name, slug, base_url, credential_ref, status)
        VALUES
            ('{_GEMINI_PROVIDER_ID}'::uuid, 'Google Gemini', 'gemini',
             'https://generativelanguage.googleapis.com', 'GEMINI_API_KEY', 'active'),
            ('{_GROQ_PROVIDER_ID}'::uuid, 'Groq', 'groq',
             'https://api.groq.com/openai/v1', 'GROQ_API_KEY', 'active')
        ON CONFLICT (slug) DO NOTHING
        """
    )

    op.execute("DROP TABLE IF EXISTS email_delivery_tracking")
    op.execute("DROP TABLE IF EXISTS email_delivery_configs")
    op.execute("DROP TABLE IF EXISTS email_templates")
    op.execute("DROP TABLE IF EXISTS user_platform_roles")
    op.execute("DROP TABLE IF EXISTS auth_sessions")
    op.execute("DROP TABLE IF EXISTS magic_links")
    op.execute("DROP TABLE IF EXISTS invitations")
    op.execute("DROP TABLE IF EXISTS platform_roles")
    op.execute("DROP TABLE IF EXISTS users")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS provider_resilience_configs")
    op.execute("DROP TABLE IF EXISTS audit_logs")
    op.execute("DROP TABLE IF EXISTS semantic_cache")
    op.execute("DROP TABLE IF EXISTS usage_records")
    op.execute("DROP TABLE IF EXISTS provider_attempts")
    op.execute("DROP TABLE IF EXISTS request_traces")
    op.execute("DROP TABLE IF EXISTS eval_results")
    op.execute("DROP TABLE IF EXISTS eval_runs")
    op.execute("DROP TABLE IF EXISTS eval_cases")
    op.execute("DROP TABLE IF EXISTS eval_datasets")
    op.execute("ALTER TABLE IF EXISTS prompts DROP CONSTRAINT IF EXISTS fk_prompts_prompt_versions")
    op.execute("DROP TABLE IF EXISTS prompt_versions")
    op.execute("DROP TABLE IF EXISTS prompts")
    op.execute("DROP TABLE IF EXISTS blocked_topics")
    op.execute("DROP TABLE IF EXISTS team_guardrails")
    op.execute("DROP TABLE IF EXISTS provider_rate_limits")
    op.execute("DROP TABLE IF EXISTS team_rate_limits")
    op.execute("DROP TABLE IF EXISTS team_budgets")
    op.execute("DROP TABLE IF EXISTS routing_policy_models")
    op.execute("ALTER TABLE IF EXISTS teams DROP CONSTRAINT IF EXISTS fk_teams_routing_policies")
    op.execute("DROP TABLE IF EXISTS routing_policies")
    op.execute("DROP TABLE IF EXISTS api_keys")
    op.execute("DROP TABLE IF EXISTS teams")
    op.execute("DROP TABLE IF EXISTS model_pricing")
    op.execute("DROP TABLE IF EXISTS models")
    op.execute("DROP TABLE IF EXISTS providers")

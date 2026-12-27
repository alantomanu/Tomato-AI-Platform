"""Add shadow comparison storage for candidate-model traffic.

Revision ID: tomato003_shadow
Revises: tomato002_provider_rpd
Create Date: 2026-12-27

Live gateway responses stay on the hot path. Shadow jobs persist comparison
rows after the client response. Team and time indexes support the report.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "tomato003_shadow"
down_revision: str | None = "tomato002_provider_rpd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE shadow_comparisons (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            team_id UUID NOT NULL,
            request_id TEXT NOT NULL,
            live_model TEXT NOT NULL,
            candidate_model TEXT NOT NULL,
            live_latency_ms BIGINT,
            candidate_latency_ms BIGINT,
            live_cost_inr NUMERIC(18, 8),
            candidate_cost_inr NUMERIC(18, 8),
            outputs_match BOOLEAN,
            status TEXT NOT NULL DEFAULT 'queued',
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_shadow_comparisons_status CHECK (status IN ('queued', 'completed', 'failed')),
            CONSTRAINT fk_shadow_comparisons_teams FOREIGN KEY (team_id) REFERENCES teams (id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_shadow_comparisons_team_id_created_at ON shadow_comparisons (team_id, created_at)"
    )
    op.execute("CREATE INDEX ix_shadow_comparisons_request_id ON shadow_comparisons (request_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_shadow_comparisons_request_id")
    op.execute("DROP INDEX IF EXISTS ix_shadow_comparisons_team_id_created_at")
    op.execute("DROP TABLE IF EXISTS shadow_comparisons")

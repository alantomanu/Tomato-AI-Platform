"""Bind semantic cache rows to requested model and response format.

Revision ID: tomato005_cache_scope
Revises: tomato004_usage_created
Create Date: 2026-12-27

Exact cache keys already hash the requested model and response format.
Semantic lookup must use the same identity so a nearby prompt cannot
return another model's completion. Existing rows keep an empty scope
and expire with TTL; new writes store the live request identity.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "tomato005_cache_scope"
down_revision: str | None = "tomato004_usage_created"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE semantic_cache
            ADD COLUMN IF NOT EXISTS requested_model TEXT NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS response_format_digest TEXT NOT NULL DEFAULT ''
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_semantic_cache_team_requested_model_expires
            ON semantic_cache (team_id, requested_model, expires_at)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_semantic_cache_team_requested_model_expires")
    op.execute(
        """
        ALTER TABLE semantic_cache
            DROP COLUMN IF EXISTS response_format_digest,
            DROP COLUMN IF EXISTS requested_model
        """
    )

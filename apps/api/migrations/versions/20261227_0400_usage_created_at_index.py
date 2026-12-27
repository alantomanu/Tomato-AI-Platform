"""Index usage_records by created_at for daily spend reports.

Revision ID: tomato004_usage_created
Revises: tomato003_shadow
Create Date: 2026-12-27

MCP and operator spend windows filter usage_records by created_at, then group
by team. The existing (team_id, created_at) index does not lead with time.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "tomato004_usage_created"
down_revision: str | None = "tomato003_shadow"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_usage_records_created_at ON usage_records (created_at)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_usage_records_created_at")

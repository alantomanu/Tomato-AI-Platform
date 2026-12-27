"""Index operator trace and usage list sorts.

Revision ID: tomato006_list_sort
Revises: tomato005_cache_scope
Create Date: 2026-12-27

Admin traces default to newest first and can sort by latency. Usage already
has a created_at index; traces need the same leading time index plus latency.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "tomato006_list_sort"
down_revision: str | None = "tomato005_cache_scope"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_request_traces_created_at ON request_traces (created_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_request_traces_latency_created_at "
        "ON request_traces (total_latency_ms, created_at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_request_traces_latency_created_at")
    op.execute("DROP INDEX IF EXISTS ix_request_traces_created_at")

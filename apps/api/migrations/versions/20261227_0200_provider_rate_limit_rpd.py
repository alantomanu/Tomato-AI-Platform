"""Add requests-per-day to provider rate limits.

Revision ID: tomato002_provider_rpd
Revises: tomato001_schema
Create Date: 2026-12-27

Provider RPM/TPM already exist. Daily caps are stored here and enforced with
Redis counters. Missing rows remain unlimited.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "tomato002_provider_rpd"
down_revision: str | None = "tomato001_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE provider_rate_limits
        ADD COLUMN requests_per_day INTEGER
        """
    )
    op.execute(
        """
        ALTER TABLE provider_rate_limits
        ADD CONSTRAINT ck_provider_rate_limits_rpd
        CHECK (requests_per_day IS NULL OR requests_per_day > 0)
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE provider_rate_limits DROP CONSTRAINT IF EXISTS ck_provider_rate_limits_rpd"
    )
    op.execute("ALTER TABLE provider_rate_limits DROP COLUMN IF EXISTS requests_per_day")

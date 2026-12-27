"""Store thinking tokens beside billed input and output counts.

Revision ID: tomato007_thinking_tokens
Revises: tomato006_list_sort
Create Date: 2026-12-27

Operators need input, visible output, and thinking counts separately.
thinking_tokens is a display split of billed usage, not a list filter, so
no extra index is added. Existing rows default to 0.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "tomato007_thinking_tokens"
down_revision: str | None = "tomato006_list_sort"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "provider_attempts",
        sa.Column("thinking_tokens", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "usage_records",
        sa.Column(
            "thinking_tokens",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_check_constraint(
        "ck_usage_records_thinking_tokens",
        "usage_records",
        "thinking_tokens >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_usage_records_thinking_tokens", "usage_records", type_="check")
    op.drop_column("usage_records", "thinking_tokens")
    op.drop_column("provider_attempts", "thinking_tokens")

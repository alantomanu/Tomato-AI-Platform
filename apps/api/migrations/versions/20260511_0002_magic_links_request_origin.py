"""Add request_origin to magic_links for client binding."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "fsdp003_ml_request_origin"
down_revision: str | None = "fsdp002_faculty_role_to_member"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "magic_links",
        sa.Column("request_origin", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("magic_links", "request_origin")

"""Add request_device_fingerprint JSON to magic_links."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "fsdp004_ml_device_fingerprint"
down_revision: str | None = "fsdp003_ml_request_origin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "magic_links",
        sa.Column("request_device_fingerprint", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("magic_links", "request_device_fingerprint")

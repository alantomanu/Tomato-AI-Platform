"""Rename legacy platform role key ``faculty`` -> ``member`` for existing databases.

Revision ID: fsdp002_faculty_role_to_member
Revises: fsdp001_identity_invite_baseline
Create Date: 2026-05-10

Fresh installs already seed ``member`` from the baseline revision; this migration is
idempotent for databases created before that rename.

Note: ``revision`` must fit ``alembic_version.version_num`` (varchar(32)) in this project.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "fsdp002_faculty_role_to_member"
down_revision: str | None = "fsdp001_identity_invite_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        sa.text("UPDATE platform_roles SET role_key = 'member' WHERE role_key = 'faculty'"),
    )
    op.execute(sa.text("UPDATE invitations SET role = 'member' WHERE role = 'faculty'"))
    op.execute(
        sa.text(
            "UPDATE invitations SET roles = "
            "replace(roles::text, 'faculty', 'member')::jsonb "
            "WHERE roles::text LIKE '%faculty%'",
        ),
    )


def downgrade() -> None:
    """Best-effort reverse; JSONB ``roles`` arrays are not safely reversible here."""
    op.execute(
        sa.text("UPDATE platform_roles SET role_key = 'faculty' WHERE role_key = 'member'"),
    )
    op.execute(sa.text("UPDATE invitations SET role = 'faculty' WHERE role = 'member'"))

"""Well-known tenant identifiers aligned with the baseline Alembic migration."""

from __future__ import annotations

import uuid

# Must match ``_DEFAULT_TENANT_ID`` in ``apps/api/migrations/versions/20260209_0000_*.py``.
DEFAULT_TENANT_ID = uuid.UUID("d0000000-0000-4000-8000-000000000001")

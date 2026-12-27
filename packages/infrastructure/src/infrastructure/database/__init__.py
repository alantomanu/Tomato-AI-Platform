"""Relational persistence: shared ORM metadata and satellite table mappings."""

from __future__ import annotations

# Register all tables on ``Base.metadata`` (import side effects).
import infrastructure.database.legacy_auth_models  # noqa: F401
import infrastructure.database.outbox_models  # noqa: F401
import infrastructure.database.tomato_models  # noqa: F401
from infrastructure.database.models import Base

__all__ = ["Base"]

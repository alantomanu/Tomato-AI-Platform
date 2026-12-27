"""Neutral records for public invitation registration (application ↔ infrastructure)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class InvitationPublicRecord:
    id: str
    tenant_id: uuid.UUID
    email: str
    status: str
    expires_at: datetime
    metadata: dict[str, Any] | None
    roles_json: Any
    role_single: str


@dataclass(frozen=True)
class PlatformUserPublicRecord:
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    email: str


@dataclass(frozen=True)
class AcceptPersistenceOutcome:
    user_id: uuid.UUID
    email: str
    primary_role: str

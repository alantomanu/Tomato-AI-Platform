"""Neutral records crossing the application ↔ infrastructure boundary."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class PlatformUserAdminRecord:
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    email: str
    status: str
    created_at: datetime | None
    last_login_at: datetime | None
    assessment_demo_user: bool


@dataclass(frozen=True)
class InvitationAdminRecord:
    id: str
    email: str
    invitee_name: str | None
    roles_value: Any
    status: str
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class NewInvitationPayload:
    id: str
    tenant_id: uuid.UUID
    email: str
    invitee_name: str
    primary_role: str
    roles: list[str]
    invited_by: str
    token_hash: str
    created_at: datetime
    expires_at: datetime
    metadata_json: dict[str, Any] | None = None

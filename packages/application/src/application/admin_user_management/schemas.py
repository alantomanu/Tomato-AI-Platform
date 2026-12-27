"""Pydantic request/response models for admin user management HTTP API."""

from __future__ import annotations

from typing import Any

from domain.platform_roles import (
    ALLOWED_PLATFORM_ROLE_KEYS,
    coerce_platform_roles_from_json,
    normalize_roles_values_for_request,
)
from pydantic import BaseModel, EmailStr, Field, field_validator

ALLOWED_ROLES: frozenset[str] = ALLOWED_PLATFORM_ROLE_KEYS


def normalize_roles_values(raw: list[str]) -> list[str]:
    return normalize_roles_values_for_request(raw)


class UserManagementSummaryResponse(BaseModel):
    total_users: int
    users_with_admin_role: int
    pending_invitations: int


class AdminUserRow(BaseModel):
    id: str
    name: str
    email: str
    roles: list[str]
    status: str
    invited_on: str
    last_active: str | None
    assessment_demo_user: bool = False


class AdminUserListResponse(BaseModel):
    users: list[AdminUserRow]


class AdminInvitationRow(BaseModel):
    id: str
    email: str
    invitee_name: str | None = None
    roles: list[str]
    status: str
    invited_on: str
    expires_at: str


class AdminInvitationListResponse(BaseModel):
    invitations: list[AdminInvitationRow]


class RolesBody(BaseModel):
    roles: list[str] = Field(..., min_length=1)


class AssessmentDemoUserBody(BaseModel):
    assessment_demo_user: bool


class CreateInvitationBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    roles: list[str] = Field(..., min_length=1, max_length=8)
    expires_in_days: int = Field(default=7, ge=1, le=90)

    @field_validator("name")
    @classmethod
    def name_non_empty(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError("Name cannot be empty.")
        return s

    @field_validator("email", mode="before")
    @classmethod
    def email_strip_lower(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("roles")
    @classmethod
    def roles_normalized(cls, v: list[str]) -> list[str]:
        return normalize_roles_values(v)


class CreateInvitationResponse(BaseModel):
    id: str
    email: str
    roles: list[str]
    expires_at: str
    message: str


class ReregisterInvitationBody(BaseModel):
    expires_in_days: int = Field(default=7, ge=1, le=90)


def roles_from_jsonb(value: Any) -> list[str]:
    return coerce_platform_roles_from_json(value)


def admin_invitation_row(inv: object) -> AdminInvitationRow:
    """Build row from ORM ``DbInvitation`` (duck-typed)."""
    r = roles_from_jsonb(getattr(inv, "roles"))
    return AdminInvitationRow(
        id=getattr(inv, "id"),
        email=getattr(inv, "email"),
        invitee_name=getattr(inv, "invitee_name"),
        roles=sorted(set(r)),
        status=getattr(inv, "status"),
        invited_on=getattr(inv, "created_at").isoformat(),
        expires_at=getattr(inv, "expires_at").isoformat(),
    )

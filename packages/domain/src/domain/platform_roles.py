"""Platform role keys — single source of truth for allowed keys and normalization."""

from __future__ import annotations

from typing import Any

ALLOWED_PLATFORM_ROLE_KEYS: frozenset[str] = frozenset({"admin", "member", "super_admin"})


def normalize_roles_values_for_request(raw: list[str]) -> list[str]:
    """Validate and dedupe platform role keys from an admin request body."""
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        r = str(item).strip().lower()
        if r not in ALLOWED_PLATFORM_ROLE_KEYS:
            raise ValueError(
                f"Invalid role: {item}. Allowed: admin, member, super_admin.",
            )
        if r not in seen:
            seen.add(r)
            out.append(r)
    if not out:
        raise ValueError("At least one role is required.")
    if "super_admin" in out:
        out = [role for role in out if role != "admin"]
    return out


def coerce_platform_roles_from_json(value: Any) -> list[str]:
    """Parse persisted JSON role list into ordered unique keys, defaulting to member."""
    if not isinstance(value, list):
        return ["member"]
    out: list[str] = []
    for x in value:
        if isinstance(x, str):
            r = x.strip().lower()
            if r in ALLOWED_PLATFORM_ROLE_KEYS and r not in out:
                out.append(r)
    return out or ["member"]


def normalize_stored_platform_roles(stored_roles: list[str] | None) -> list[str]:
    """Normalize persisted platform roles for API/session responses."""
    raw = [str(x).strip().lower() for x in (stored_roles or []) if x]
    return raw or ["member"]


def role_keys_from_invitation_fields(roles_json: Any, role_single: Any) -> list[str]:
    """Derive platform role keys from a public invitation row (JSON list + legacy single)."""
    raw: Any = roles_json
    if not isinstance(raw, list):
        r = str(role_single).strip().lower()
        return [r] if r in ALLOWED_PLATFORM_ROLE_KEYS else ["member"]
    out: list[str] = []
    for x in raw:
        if isinstance(x, str):
            r = x.strip().lower()
            if r in ALLOWED_PLATFORM_ROLE_KEYS and r not in out:
                out.append(r)
    if out:
        return out
    r = str(role_single).strip().lower()
    return [r] if r in ALLOWED_PLATFORM_ROLE_KEYS else ["member"]

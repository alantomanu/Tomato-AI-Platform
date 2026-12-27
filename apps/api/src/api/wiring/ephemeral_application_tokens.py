"""Mint ephemeral JWTs for a registered application (browser-safe, revocable)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from infrastructure.database.models import ApiApplication

from api.security.ephemeral_token_store import register_ephemeral_owner

if TYPE_CHECKING:
    from infrastructure.adapters.auth.token_service import JWTTokenService


def _resolve_scopes(row: ApiApplication, scope_param: str | None) -> list[str]:
    allowed = [str(s) for s in (row.allowed_scopes or []) if isinstance(s, str)]
    if not scope_param or not scope_param.strip():
        return allowed
    requested = [s for s in scope_param.strip().split() if s]
    granted = [s for s in requested if s in allowed]
    if not granted:
        return []
    return granted


async def mint_ephemeral_for_application(
    *,
    row: ApiApplication,
    token_service: JWTTokenService,
    expires_in_seconds: int,
    scope_param: str | None,
) -> tuple[str, int, str, str]:
    """Return ``(access_token, expires_in, scope_joined, jti)``."""
    scopes = _resolve_scopes(row, scope_param)
    if not scopes:
        msg = "No valid scopes for this client."
        raise ValueError(msg)
    jti = str(uuid.uuid4())
    token = token_service.generate_ephemeral_access_token(
        client_id=row.client_id,
        tenant_id=str(row.tenant_id),
        scopes=scopes,
        expires_in_seconds=expires_in_seconds,
        jti=jti,
    )
    await register_ephemeral_owner(jti, row.client_id, expires_in_seconds)
    scope_joined = " ".join(scopes)
    return token, expires_in_seconds, scope_joined, jti

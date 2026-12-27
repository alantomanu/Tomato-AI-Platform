"""Tomato gateway API-key authentication."""

from __future__ import annotations

from domain.tomato.errors import TomatoAuthenticationError

from application.tomato.api_key_hashing import hash_api_key
from application.tomato.ports import ApiKeyRecord, ApiKeyRepository


async def authenticate_bearer_key(
    authorization: str | None,
    keys: ApiKeyRepository,
    pepper: str,
) -> ApiKeyRecord:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise TomatoAuthenticationError("missing bearer token", code="missing_api_key")
    raw = authorization.split(" ", 1)[1].strip()
    if not raw:
        raise TomatoAuthenticationError("malformed bearer token", code="malformed_api_key")
    record = await keys.get_by_hash(hash_api_key(raw, pepper))
    if record is None:
        raise TomatoAuthenticationError("unknown api key", code="unknown_api_key")
    if record.status != "active":
        raise TomatoAuthenticationError("api key is not active", code="revoked_api_key")
    if record.team_status != "active":
        raise TomatoAuthenticationError("team is not active", code="inactive_team")
    return record

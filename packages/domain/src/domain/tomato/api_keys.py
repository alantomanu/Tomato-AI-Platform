"""Tomato API key generation helpers. Raw keys are never persisted."""

from __future__ import annotations

import secrets

API_KEY_PREFIX = "tom_"
_PREFIX_LENGTH = 12


def generate_raw_api_key() -> str:
    """Return a new opaque Tomato API key. Callers must hash before storage."""
    return f"{API_KEY_PREFIX}{secrets.token_urlsafe(32)}"


def api_key_prefix(raw_key: str) -> str:
    """Safe identifier shown in listings. Never the full secret."""
    cleaned = raw_key.strip()
    if len(cleaned) < _PREFIX_LENGTH:
        return cleaned
    return cleaned[:_PREFIX_LENGTH]

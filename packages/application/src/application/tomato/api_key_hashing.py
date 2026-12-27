"""HMAC hashing for Tomato API keys."""

from __future__ import annotations

import hashlib
import hmac


def hash_api_key(raw_key: str, pepper: str) -> str:
    """Return a hex HMAC-SHA256 of the raw key. The raw key is never stored."""
    return hmac.new(pepper.encode("utf-8"), raw_key.encode("utf-8"), hashlib.sha256).hexdigest()


def api_keys_match(raw_key: str, stored_hash: str, pepper: str) -> bool:
    candidate = hash_api_key(raw_key, pepper)
    return hmac.compare_digest(candidate, stored_hash)

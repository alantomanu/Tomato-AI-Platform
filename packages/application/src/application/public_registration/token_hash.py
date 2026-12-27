"""Invitation token hashing (shared by public registration use cases)."""

from __future__ import annotations

import hashlib


def invitation_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

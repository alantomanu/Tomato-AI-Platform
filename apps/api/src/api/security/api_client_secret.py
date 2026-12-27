"""PBKDF2 hashing for application ``client_secret`` values (stored server-side only)."""

from __future__ import annotations

import hashlib
import secrets


def hash_client_secret(plain_secret: str) -> tuple[str, str]:
    """Return ``(salt_hex, derived_key_hex)`` suitable for persistence."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        plain_secret.encode("utf-8"),
        salt.encode("ascii"),
        310_000,
    ).hex()
    return salt, dk


def verify_client_secret(plain_secret: str, salt_hex: str, stored_hex: str) -> bool:
    """Constant-time compare of a presented secret against stored PBKDF2 output."""
    calc = hashlib.pbkdf2_hmac(
        "sha256",
        plain_secret.encode("utf-8"),
        salt_hex.encode("ascii"),
        310_000,
    ).hex()
    return secrets.compare_digest(calc, stored_hex)

"""Application-layer encryption for portrait blobs before object storage."""

from __future__ import annotations

from cryptography.fernet import Fernet


def portrait_fernet(key_material: str) -> Fernet:
    """Build Fernet from ``API_PORTRAIT_ENCRYPTION_FERNET_KEY`` (urlsafe base64)."""
    return Fernet(key_material.strip().encode())


def encrypt_portrait_bytes(fernet: Fernet, plaintext: bytes) -> bytes:
    return fernet.encrypt(plaintext)

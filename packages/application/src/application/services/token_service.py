"""Token service for generating access and refresh tokens."""

import secrets
from typing import Protocol


class TokenGenerationResult:
    """Result of token generation."""

    def __init__(self, access_token: str, refresh_token: str, refresh_token_hash: str) -> None:
        """Initialize token generation result."""
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.refresh_token_hash = refresh_token_hash


class HashingService(Protocol):
    """Protocol for hashing service."""

    def hash(self, value: str) -> str:
        """Hash a value."""
        ...

    def verify(self, value: str, hashed: str) -> bool:
        """Verify a value against its hash."""
        ...


class TokenService:
    """
    Service for token generation and management.

    Handles both access tokens (short-lived JWT) and refresh tokens (longer-lived, opaque).
    """

    def __init__(self, hashing_service: HashingService) -> None:
        """Initialize token service."""
        self._hashing_service = hashing_service

    def generate_refresh_token(self) -> tuple[str, str]:
        """
        Generate a new refresh token and its hash.

        Refresh tokens are cryptographically secure random strings.
        Only the hash is stored server-side.

        Returns:
            Tuple of (refresh_token, refresh_token_hash)
        """
        refresh_token = secrets.token_urlsafe(64)
        refresh_token_hash = self._hashing_service.hash(refresh_token)
        return refresh_token, refresh_token_hash

    def verify_refresh_token(self, refresh_token: str, stored_hash: str) -> bool:
        """
        Verify a refresh token against its stored hash.

        Args:
            refresh_token: Raw refresh token from client
            stored_hash: Stored hash from database

        Returns:
            True if token matches hash
        """
        return self._hashing_service.verify(refresh_token, stored_hash)

    def hash_refresh_token(self, refresh_token: str) -> str:
        """
        Hash a refresh token for storage.

        Args:
            refresh_token: Raw refresh token

        Returns:
            Hashed token
        """
        return self._hashing_service.hash(refresh_token)

"""Secure token generator implementation."""

import secrets


class SecureRandomTokenGenerator:
    """
    Cryptographically secure random token generator.

    Uses Python's secrets module for generating secure tokens
    suitable for magic links and session IDs.
    """

    def generate(self, length: int = 32) -> str:
        """
        Generate a secure random token.

        Args:
            length: Token length in bytes (default: 32)

        Returns:
            URL-safe token string
        """
        return secrets.token_urlsafe(length)

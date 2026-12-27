"""Password hashing service implementation."""

import hashlib
import hmac


class HMACHashingService:
    """
    HMAC-based hashing service for tokens.

    Uses HMAC-SHA256 for token hashing. This is suitable for
    magic link tokens where we need to verify tokens against hashes.
    """

    def __init__(self, secret_key: str) -> None:
        """
        Initialize hashing service.

        Args:
            secret_key: Secret key for HMAC
        """
        self._secret_key = secret_key.encode("utf-8")

    def hash(self, value: str) -> str:
        """
        Hash a value using HMAC-SHA256.

        Args:
            value: Value to hash

        Returns:
            Hexadecimal hash string
        """
        h = hmac.new(self._secret_key, value.encode("utf-8"), hashlib.sha256)
        return h.hexdigest()

    def verify(self, value: str, hashed: str) -> bool:
        """
        Verify a value against its hash.

        Uses constant-time comparison to prevent timing attacks.

        Args:
            value: Plain value
            hashed: Hashed value

        Returns:
            True if value matches hash
        """
        computed_hash = self.hash(value)
        return hmac.compare_digest(computed_hash, hashed)

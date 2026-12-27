"""Gateway interfaces for authentication external services."""

from abc import abstractmethod
from typing import Protocol


class EmailService(Protocol):
    """
    Email service gateway interface.

    Following the gateway pattern, this interface is defined in the
    application layer and implemented in the infrastructure layer.
    """

    @abstractmethod
    async def send_magic_link(
        self,
        to_email: str,
        magic_link_url: str,
        expires_in_minutes: int
    ) -> None:
        """
        Send a magic link email to the user.

        Args:
            to_email: Recipient email address
            magic_link_url: Full URL with magic link token
            expires_in_minutes: How long the link is valid

        Raises:
            InfrastructureError: If email sending fails
        """
        ...


class TokenService(Protocol):
    """
    Token service gateway interface for JWT operations.

    Following the gateway pattern, this interface is defined in the
    application layer and implemented in the infrastructure layer.
    """

    @abstractmethod
    def generate_jwt(
        self,
        user_id: str,
        role: str,
        session_id: str,
        expires_in_seconds: int
    ) -> str:
        """
        Generate a JWT token.

        Args:
            user_id: User identifier
            role: User role
            session_id: Session identifier
            expires_in_seconds: Token validity duration

        Returns:
            JWT token string
        """
        ...

    @abstractmethod
    def verify_jwt(self, token: str) -> dict[str, str]:
        """
        Verify and decode a JWT token.

        Args:
            token: JWT token to verify

        Returns:
            Decoded token payload

        Raises:
            InvalidTokenError: If token is invalid or expired
        """
        ...


class PasswordHashingService(Protocol):
    """
    Password hashing service for token hashing.

    Used for securely hashing magic link tokens before storage.
    """

    @abstractmethod
    def hash(self, value: str) -> str:
        """
        Hash a value (e.g., magic link token).

        Args:
            value: Value to hash

        Returns:
            Hashed value
        """
        ...

    @abstractmethod
    def verify(self, value: str, hashed: str) -> bool:
        """
        Verify a value against its hash.

        Args:
            value: Plain value
            hashed: Hashed value

        Returns:
            True if value matches hash
        """
        ...


class SecureTokenGenerator(Protocol):
    """
    Secure token generator for magic links.

    Generates cryptographically secure random tokens.
    """

    @abstractmethod
    def generate(self, length: int = 32) -> str:
        """
        Generate a secure random token.

        Args:
            length: Token length in bytes

        Returns:
            URL-safe token string
        """
        ...

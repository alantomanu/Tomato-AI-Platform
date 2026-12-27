"""JWT token service implementation."""

from datetime import datetime, timedelta
from typing import Any

import jwt
from domain.errors.auth_errors import InvalidTokenError as DomainInvalidTokenError
from jwt.exceptions import DecodeError, ExpiredSignatureError, InvalidTokenError


class JWTTokenService:
    """
    JWT token service implementation.

    Provides JWT generation and verification using PyJWT library.
    """

    def __init__(self, secret_key: str, algorithm: str = "HS256") -> None:
        """
        Initialize JWT token service.

        Args:
            secret_key: Secret key for JWT signing
            algorithm: JWT algorithm (default: HS256)
        """
        self._secret_key = secret_key
        self._algorithm = algorithm

    def generate_jwt(
        self,
        user_id: str,
        role: str,
        session_id: str,
        expires_in_seconds: int,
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
        now = datetime.utcnow()
        expiration = now + timedelta(seconds=expires_in_seconds)

        payload = {
            "sub": user_id,
            "role": role,
            "sid": session_id,
            "iat": now,
            "exp": expiration,
        }

        token = jwt.encode(payload, self._secret_key, algorithm=self._algorithm)
        return token

    def generate_application_access_token(
        self,
        *,
        client_id: str,
        tenant_id: str,
        scopes: list[str],
        expires_in_seconds: int,
    ) -> str:
        """Issue a JWT for a registered application (``typ`` = ``app``)."""
        now = datetime.utcnow()
        expiration = now + timedelta(seconds=expires_in_seconds)
        payload: dict[str, Any] = {
            "sub": client_id,
            "typ": "app",
            "tid": tenant_id,
            "scope": " ".join(scopes),
            "iat": now,
            "exp": expiration,
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def generate_ephemeral_access_token(
        self,
        *,
        client_id: str,
        tenant_id: str,
        scopes: list[str],
        expires_in_seconds: int,
        jti: str,
    ) -> str:
        """Issue a short-lived browser-safe JWT for an API app (``typ`` = ``ephem``).

        Minted only when the caller already holds a valid ``typ: app`` machine token.
        ``jti`` is used for server-side revocation before natural expiry.
        """
        now = datetime.utcnow()
        expiration = now + timedelta(seconds=expires_in_seconds)
        payload: dict[str, Any] = {
            "sub": client_id,
            "typ": "ephem",
            "tid": tenant_id,
            "scope": " ".join(scopes),
            "jti": jti,
            "azp": client_id,
            "iat": now,
            "exp": expiration,
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def decode_verified_token(self, token: str) -> dict[str, Any]:
        """Decode a JWT issued by this service (user session or application token)."""
        return jwt.decode(
            token,
            self._secret_key,
            algorithms=[self._algorithm],
            options={"verify_exp": True},
        )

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
        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"verify_exp": True},
            )
            return {
                "user_id": str(payload.get("sub", "")),
                "role": str(payload.get("role", "")),
                "session_id": str(payload.get("sid", "")),
            }
        except ExpiredSignatureError:
            raise DomainInvalidTokenError("Token has expired")
        except (DecodeError, InvalidTokenError) as e:
            raise DomainInvalidTokenError(f"Invalid token: {str(e)}")

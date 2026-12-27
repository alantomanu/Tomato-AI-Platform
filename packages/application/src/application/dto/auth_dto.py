"""Data transfer objects for authentication use cases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class DeviceContextDTO:
    """DTO for device context information."""

    user_agent: str | None = None
    ip_address: str | None = None
    headers: dict[str, str] | None = None


@dataclass(frozen=True)
class MagicLinkRequestDTO:
    """DTO for requesting a magic link."""

    email: str
    #: Browser ``Origin`` (or equivalent) where the user requested the link; binds verify step.
    client_origin: str | None = None
    #: Client metadata at request time; binds verify to the same browser / network context.
    request_device: DeviceContextDTO | None = None


@dataclass(frozen=True)
class MagicLinkVerifyDTO:
    """DTO for verifying a magic link token."""

    token: str
    #: Browser origin at verify time; must match the origin stored when the link was requested.
    client_origin: str | None = None


@dataclass(frozen=True)
class FacialLoginImageDTO:
    """DTO for face-only sign-in (image only; user resolved via biometric search)."""

    image_data: bytes
    image_format: str


@dataclass(frozen=True)
class SessionDTO:
    """DTO for authentication session information."""

    session_id: str
    user_id: str
    email: str
    role: str
    display_name: str
    created_at: datetime
    expires_at: datetime
    is_active: bool


@dataclass(frozen=True)
class AuthTokenDTO:
    """DTO for authentication tokens (JWT)."""

    access_token: str
    token_type: str
    expires_in: int


@dataclass(frozen=True)
class MagicLinkResponseDTO:
    """DTO for magic link request response."""

    message: str
    email: str
    expires_in_minutes: int


@dataclass(frozen=True)
class LoginResponseDTO:
    """DTO for successful login response."""

    session: SessionDTO
    message: str
    access_token: str


@dataclass(frozen=True)
class RefreshTokenRequestDTO:
    """DTO for refresh token request."""

    refresh_token: str
    device_context: DeviceContextDTO


@dataclass(frozen=True)
class RefreshTokenResponseDTO:
    """DTO for refresh token response."""

    access_token: str
    refresh_token: str
    session_id: str
    expires_in_seconds: int

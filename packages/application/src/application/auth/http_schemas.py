"""
HTTP-shaped auth request/response models (Pydantic only).

Used by the API for OpenAPI and validation, but defined here so the application
package stays free of FastAPI imports.
"""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class MagicLinkRequestSchema(BaseModel):
    """Request body for requesting a magic link."""

    email: EmailStr = Field(..., description="Email address to send magic link")
    turnstile_token: str = Field(
        default="",
        max_length=8192,
        description="Cloudflare Turnstile token when API Turnstile + magic-link verification is enabled",
    )


class MagicLinkResponseSchema(BaseModel):
    """Response body for magic link request."""

    message: str
    email: str
    expires_in_minutes: int


class MagicLinkVerifySchema(BaseModel):
    """Request body for verifying a magic link."""

    token: str = Field(..., min_length=32, description="Magic link token")


class SessionSchema(BaseModel):
    """Session information returned to clients."""

    session_id: str
    user_id: str
    email: str
    role: str
    display_name: str
    created_at: datetime
    expires_at: datetime
    is_active: bool


class LoginResponseSchema(BaseModel):
    """Successful login response body."""

    session: SessionSchema
    message: str


class LogoutResponseSchema(BaseModel):
    """Logout response body."""

    message: str


class ErrorResponseSchema(BaseModel):
    """Documented error response shape for OpenAPI."""

    error_code: str
    message: str


class RefreshTokenRequestSchema(BaseModel):
    """Refresh token request body."""

    refresh_token: str = Field(..., min_length=32, description="Refresh token")


class RefreshTokenResponseSchema(BaseModel):
    """Refresh token response body."""

    access_token: str
    refresh_token: str
    session_id: str
    expires_in_seconds: int


class FacialLoginChallengeResponseSchema(BaseModel):
    """Signed challenge for face-only login liveness (embed in ``liveness_json``)."""

    challenge_token: str = Field(..., min_length=32)
    expires_at_ms: int = Field(..., description="Unix epoch milliseconds when the challenge JWT expires")


class FacialLoginChallengeRequestSchema(BaseModel):
    """Optional body for facial-login challenge (Turnstile when configured)."""

    turnstile_token: str = Field(
        default="",
        max_length=8192,
        description="Cloudflare Turnstile token; required when API_TURNSTILE_SECRET_KEY is set",
    )

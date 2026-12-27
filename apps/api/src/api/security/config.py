"""Security configuration for the backend API.

This module defines comprehensive security settings including:
- Rate limiting
- CORS
- Security headers
- CSRF protection
- Session security
- Input validation
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings


class SecurityHeadersSettings(BaseSettings):
    """Security headers configuration."""

    # Content Security Policy
    csp_enabled: bool = Field(default=True, description="Enable Content Security Policy")
    csp_directives: str = Field(
        default=(
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'"
        ),
        description="Content Security Policy directives",
    )

    # HSTS (HTTP Strict Transport Security)
    hsts_enabled: bool = Field(default=True, description="Enable HSTS")
    hsts_max_age: int = Field(default=31536000, description="HSTS max age in seconds (1 year)")
    hsts_include_subdomains: bool = Field(default=True, description="Include subdomains in HSTS")
    hsts_preload: bool = Field(default=False, description="Enable HSTS preload")

    # Other security headers
    x_frame_options: str = Field(default="DENY", description="X-Frame-Options header value")
    x_content_type_options: str = Field(
        default="nosniff", description="X-Content-Type-Options header value"
    )
    x_xss_protection: str = Field(
        default="1; mode=block", description="X-XSS-Protection header value"
    )
    referrer_policy: str = Field(
        default="strict-origin-when-cross-origin", description="Referrer-Policy header value"
    )
    permissions_policy: str = Field(
        default="geolocation=(), microphone=(), camera=()",
        description="Permissions-Policy header value",
    )

    class Config:
        env_prefix = "SECURITY_HEADERS_"


class RateLimitSettings(BaseSettings):
    """Rate limiting configuration."""

    # Global rate limiting
    enabled: bool = Field(default=True, description="Enable rate limiting")
    storage_backend: Literal["memory", "redis"] = Field(
        default="memory", description="Rate limit storage backend"
    )
    redis_url: str | None = Field(default=None, description="Redis URL for distributed rate limiting")

    # Per-endpoint rate limits
    default_requests_per_minute: int = Field(
        default=60, description="Default requests per minute per IP"
    )
    auth_requests_per_minute: int = Field(
        default=5, description="Auth endpoint requests per minute per IP"
    )
    magic_link_requests_per_hour: int = Field(
        default=10, description="Magic link requests per hour per email"
    )

    # Burst protection
    burst_size: int = Field(default=10, description="Maximum burst size")

    class Config:
        env_prefix = "RATE_LIMIT_"


class CSRFSettings(BaseSettings):
    """CSRF protection configuration."""

    enabled: bool = Field(default=True, description="Enable CSRF protection")
    token_length: int = Field(default=32, description="CSRF token length in bytes")
    cookie_name: str = Field(default="csrf_token", description="CSRF cookie name")
    header_name: str = Field(default="X-CSRF-Token", description="CSRF header name")
    cookie_secure: bool = Field(default=True, description="Set Secure flag on CSRF cookie")
    cookie_samesite: Literal["strict", "lax", "none"] = Field(
        default="strict", description="SameSite attribute for CSRF cookie"
    )

    class Config:
        env_prefix = "CSRF_"


class SessionSecuritySettings(BaseSettings):
    """Session security configuration."""

    # Cookie settings
    cookie_secure: bool = Field(default=True, description="Set Secure flag on session cookies")
    cookie_httponly: bool = Field(default=True, description="Set HttpOnly flag on session cookies")
    cookie_samesite: Literal["strict", "lax", "none"] = Field(
        default="lax", description="SameSite attribute for session cookies"
    )

    # Session rotation
    rotate_refresh_tokens: bool = Field(
        default=True, description="Rotate refresh tokens on use"
    )
    detect_token_reuse: bool = Field(
        default=True, description="Detect and block refresh token reuse"
    )

    # Session limits
    max_sessions_per_user: int = Field(
        default=5, description="Maximum concurrent sessions per user"
    )
    absolute_timeout_hours: int = Field(
        default=24 * 7, description="Absolute session timeout in hours (7 days)"
    )
    idle_timeout_hours: int = Field(default=24, description="Idle session timeout in hours")

    class Config:
        env_prefix = "SESSION_SECURITY_"


class InputValidationSettings(BaseSettings):
    """Input validation configuration."""

    max_request_size_mb: int = Field(default=10, description="Maximum request size in MB")
    max_json_payload_size_mb: int = Field(
        default=1, description="Maximum JSON payload size in MB"
    )
    max_file_upload_size_mb: int = Field(
        default=50, description="Maximum file upload size in MB"
    )
    max_string_length: int = Field(
        default=10000, description="Maximum string field length"
    )

    # SQL injection protection
    enable_parameterized_queries_only: bool = Field(
        default=True, description="Only allow parameterized queries"
    )

    class Config:
        env_prefix = "INPUT_VALIDATION_"


class LoggingSecuritySettings(BaseSettings):
    """Logging security configuration."""

    # Sensitive data masking
    mask_sensitive_data: bool = Field(default=True, description="Mask sensitive data in logs")
    sensitive_fields: list[str] = Field(
        default=[
            "password",
            "token",
            "secret",
            "api_key",
            "authorization",
            "cookie",
            "session",
            "csrf",
            "refresh_token",
            "access_token",
            "magic_link",
        ],
        description="Field names to mask in logs",
    )
    email_masking_enabled: bool = Field(default=True, description="Mask email addresses in logs")
    ip_masking_enabled: bool = Field(default=False, description="Mask IP addresses in logs")

    # Log security events
    log_auth_failures: bool = Field(default=True, description="Log authentication failures")
    log_rate_limit_violations: bool = Field(default=True, description="Log rate limit violations")
    log_suspicious_activity: bool = Field(
        default=True, description="Log suspicious activity"
    )

    class Config:
        env_prefix = "LOGGING_SECURITY_"


class MonitoringSettings(BaseSettings):
    """Security monitoring and alerting configuration."""

    enabled: bool = Field(default=True, description="Enable security monitoring")

    # Alert thresholds
    failed_login_threshold: int = Field(
        default=5, description="Failed login attempts before alert"
    )
    rate_limit_violation_threshold: int = Field(
        default=10, description="Rate limit violations before alert"
    )

    # Metrics endpoint security
    metrics_authentication_required: bool = Field(
        default=True, description="Require authentication for /metrics endpoint"
    )
    metrics_allowed_ips: list[str] = Field(
        default=[], description="IP addresses allowed to access /metrics"
    )

    class Config:
        env_prefix = "MONITORING_"


@dataclass(frozen=True)
class SecurityConfig:
    """Comprehensive security configuration."""

    headers: SecurityHeadersSettings
    rate_limit: RateLimitSettings
    csrf: CSRFSettings
    session_security: SessionSecuritySettings
    input_validation: InputValidationSettings
    logging_security: LoggingSecuritySettings
    monitoring: MonitoringSettings
    environment: str

    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.environment in ("development", "dev", "qa", "test")

    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.environment in ("production", "prod")


def load_security_config(environment: str = "development") -> SecurityConfig:
    """Load security configuration from environment variables.

    Args:
        environment: The deployment environment (development, staging, production)

    Returns:
        SecurityConfig instance with loaded settings
    """
    headers = SecurityHeadersSettings()
    rate_limit = RateLimitSettings()
    csrf = CSRFSettings()
    session_security = SessionSecuritySettings()
    input_validation = InputValidationSettings()
    logging_security = LoggingSecuritySettings()
    monitoring = MonitoringSettings()

    # Adjust settings based on environment (align with py_config: dev, qa, etc.)
    if environment in ("development", "dev", "qa", "test"):
        # Relax some restrictions for development and automated tests
        csrf.enabled = False
        session_security.cookie_secure = False
        csrf.cookie_secure = False
        headers.hsts_enabled = False
        monitoring.metrics_authentication_required = False

    return SecurityConfig(
        headers=headers,
        rate_limit=rate_limit,
        csrf=csrf,
        session_security=session_security,
        input_validation=input_validation,
        logging_security=logging_security,
        monitoring=monitoring,
        environment=environment,
    )

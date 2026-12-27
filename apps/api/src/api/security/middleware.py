"""Security middleware for FastAPI application.

Implements:
- Security headers
- CSRF protection
- Request size limits
- Metrics endpoint protection
"""

import secrets
from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from api.security.config import SecurityConfig


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        super().__init__(app)
        self.config = security_config.headers

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Add security headers to response."""
        response = await call_next(request)

        # Content Security Policy
        if self.config.csp_enabled:
            response.headers["Content-Security-Policy"] = self.config.csp_directives

        # HTTP Strict Transport Security (HSTS)
        if self.config.hsts_enabled:
            hsts_value = f"max-age={self.config.hsts_max_age}"
            if self.config.hsts_include_subdomains:
                hsts_value += "; includeSubDomains"
            if self.config.hsts_preload:
                hsts_value += "; preload"
            response.headers["Strict-Transport-Security"] = hsts_value

        # X-Frame-Options
        response.headers["X-Frame-Options"] = self.config.x_frame_options

        # X-Content-Type-Options
        response.headers["X-Content-Type-Options"] = self.config.x_content_type_options

        # X-XSS-Protection
        response.headers["X-XSS-Protection"] = self.config.x_xss_protection

        # Referrer-Policy
        response.headers["Referrer-Policy"] = self.config.referrer_policy

        # Permissions-Policy
        response.headers["Permissions-Policy"] = self.config.permissions_policy

        # Remove server header to avoid information disclosure (MutableHeaders has no .pop)
        if "server" in response.headers:
            del response.headers["server"]

        return response


class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    """CSRF protection for state-changing requests."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        super().__init__(app)
        self.config = security_config.csrf
        self.safe_methods = {"GET", "HEAD", "OPTIONS", "TRACE"}

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Validate CSRF token for state-changing requests."""
        if not self.config.enabled:
            return await call_next(request)

        # Skip CSRF check for safe methods
        if request.method in self.safe_methods:
            response = await call_next(request)
            # Set CSRF token cookie for subsequent requests
            if self.config.cookie_name not in request.cookies:
                csrf_token = secrets.token_urlsafe(self.config.token_length)
                response.set_cookie(
                    key=self.config.cookie_name,
                    value=csrf_token,
                    httponly=True,
                    secure=self.config.cookie_secure,
                    samesite=self.config.cookie_samesite,
                )
            return response

        # Skip CSRF check for specific paths (e.g., health checks, public auth flows)
        path = request.url.path
        if path in ["/health", "/ready", "/ping", "/metrics"]:
            return await call_next(request)
        if path.startswith("/api/v1/auth/invitation/") or path == "/api/v1/auth/accept-invitation":
            return await call_next(request)
        if path.startswith("/api/v1/auth/magic-link/") or path == "/api/v1/auth/logout":
            return await call_next(request)
        if path.startswith("/v1/") or path.startswith("/api/eval") or path.startswith("/api/v1/tomato"):
            return await call_next(request)

        # Bearer-authenticated API clients are not vulnerable to browser CSRF the way
        # cookie-only sessions are (also allows server-side OAuth token exchange).
        authz = request.headers.get("authorization") or ""
        if authz.lower().startswith("bearer "):
            return await call_next(request)

        # Get CSRF token from cookie
        csrf_cookie = request.cookies.get(self.config.cookie_name)
        if not csrf_cookie:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "CSRF token missing", "code": "csrf_token_missing"},
            )

        # Get CSRF token from header
        csrf_header = request.headers.get(self.config.header_name)
        if not csrf_header:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={
                    "error": "CSRF token not provided in header",
                    "code": "csrf_token_not_provided",
                },
            )

        # Validate tokens match
        if not secrets.compare_digest(csrf_cookie, csrf_header):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"error": "CSRF token mismatch", "code": "csrf_token_mismatch"},
            )

        return await call_next(request)


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Limit request body size to prevent DoS attacks."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        super().__init__(app)
        self.max_size = security_config.input_validation.max_request_size_mb * 1024 * 1024

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Check request size before processing."""
        content_length = request.headers.get("content-length")

        if content_length:
            content_length_int = int(content_length)
            if content_length_int > self.max_size:
                return JSONResponse(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    content={
                        "error": "Request body too large",
                        "code": "request_too_large",
                        "max_size_mb": self.max_size / (1024 * 1024),
                    },
                )

        return await call_next(request)


class MetricsAuthenticationMiddleware(BaseHTTPMiddleware):
    """Protect metrics endpoint from unauthorized access."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        super().__init__(app)
        self.config = security_config.monitoring
        self.metrics_path = "/metrics"

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Authenticate access to metrics endpoint."""
        # Only protect /metrics endpoint
        if request.url.path != self.metrics_path:
            return await call_next(request)

        # Skip if authentication not required (e.g., development)
        if not self.config.metrics_authentication_required:
            return await call_next(request)

        # Check IP allowlist if configured
        if self.config.metrics_allowed_ips:
            client_ip = request.client.host if request.client else None
            if client_ip not in self.config.metrics_allowed_ips:
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={
                        "error": "Access to metrics endpoint forbidden",
                        "code": "metrics_access_forbidden",
                    },
                )

        # In production, you would also check for authentication token
        # This is a simplified version - add proper auth as needed
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "error": "Authentication required for metrics endpoint",
                    "code": "metrics_auth_required",
                },
            )

        return await call_next(request)


class TrustedHostMiddleware(BaseHTTPMiddleware):
    """Validate Host header to prevent host header injection attacks."""

    def __init__(self, app: ASGIApp, allowed_hosts: list[str]):
        super().__init__(app)
        self.allowed_hosts = set(allowed_hosts)

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Validate Host header."""
        host = request.headers.get("host", "").split(":")[0]

        # Allow all hosts if wildcard is in allowed list
        if "*" in self.allowed_hosts:
            return await call_next(request)

        if host not in self.allowed_hosts:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "error": "Invalid Host header",
                    "code": "invalid_host",
                },
            )

        return await call_next(request)

"""Security middleware for FastAPI application.

Implements:
- Security headers
- CSRF protection
- Request size limits
- Metrics endpoint protection
"""

from __future__ import annotations

import secrets
from http.cookies import SimpleCookie

from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api.security.config import SecurityConfig


def _header_map(scope: Scope) -> dict[str, str]:
    headers: dict[str, str] = {}
    for key, value in scope.get("headers") or []:
        headers[key.decode("latin-1")] = value.decode("latin-1")
    return headers


def _cookies(scope: Scope) -> dict[str, str]:
    raw = _header_map(scope).get("cookie")
    if not raw:
        return {}
    parsed = SimpleCookie()
    parsed.load(raw)
    return {name: morsel.value for name, morsel in parsed.items()}


async def _send_json(
    scope: Scope,
    receive: Receive,
    send: Send,
    *,
    status_code: int,
    content: dict,
) -> None:
    response = JSONResponse(status_code=status_code, content=content)
    await response(scope, receive, send)


class SecurityHeadersMiddleware:
    """Add security headers to all responses."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        self.app = app
        self.config = security_config.headers

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if self.config.csp_enabled:
                    headers["Content-Security-Policy"] = self.config.csp_directives
                if self.config.hsts_enabled:
                    hsts_value = f"max-age={self.config.hsts_max_age}"
                    if self.config.hsts_include_subdomains:
                        hsts_value += "; includeSubDomains"
                    if self.config.hsts_preload:
                        hsts_value += "; preload"
                    headers["Strict-Transport-Security"] = hsts_value
                headers["X-Frame-Options"] = self.config.x_frame_options
                headers["X-Content-Type-Options"] = self.config.x_content_type_options
                headers["X-XSS-Protection"] = self.config.x_xss_protection
                headers["Referrer-Policy"] = self.config.referrer_policy
                headers["Permissions-Policy"] = self.config.permissions_policy
                if "server" in headers:
                    del headers["server"]
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


class CSRFProtectionMiddleware:
    """CSRF protection for state-changing requests."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        self.app = app
        self.config = security_config.csrf
        self.safe_methods = {"GET", "HEAD", "OPTIONS", "TRACE"}

    def _skip_csrf(self, path: str, method: str, authorization: str) -> bool:
        if path in ["/health", "/ready", "/ping", "/metrics"]:
            return True
        if path.startswith("/api/v1/auth/invitation/") or path == "/api/v1/auth/accept-invitation":
            return True
        if path.startswith("/api/v1/auth/magic-link/") or path == "/api/v1/auth/logout":
            return True
        if path.startswith("/v1/") or path.startswith("/api/eval") or path.startswith("/api/v1/tomato"):
            return True
        if path == "/mcp" or path.startswith("/mcp/"):
            return True
        if authorization.lower().startswith("bearer "):
            return True
        return False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if not self.config.enabled:
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "GET")
        path = scope.get("path", "")
        headers = _header_map(scope)
        cookies = _cookies(scope)

        if method in self.safe_methods:
            set_cookie = self.config.cookie_name not in cookies

            async def send_with_csrf_cookie(message: Message) -> None:
                if set_cookie and message["type"] == "http.response.start":
                    response_headers = MutableHeaders(scope=message)
                    csrf_token = secrets.token_urlsafe(self.config.token_length)
                    cookie = (
                        f"{self.config.cookie_name}={csrf_token}; Path=/; HttpOnly; "
                        f"SameSite={self.config.cookie_samesite}"
                    )
                    if self.config.cookie_secure:
                        cookie += "; Secure"
                    response_headers.append("set-cookie", cookie)
                await send(message)

            await self.app(scope, receive, send_with_csrf_cookie)
            return

        if self._skip_csrf(path, method, headers.get("authorization") or ""):
            await self.app(scope, receive, send)
            return

        csrf_cookie = cookies.get(self.config.cookie_name)
        if not csrf_cookie:
            await _send_json(
                scope,
                receive,
                send,
                status_code=403,
                content={"error": "CSRF token missing", "code": "csrf_token_missing"},
            )
            return

        csrf_header = headers.get(self.config.header_name.lower())
        if not csrf_header:
            await _send_json(
                scope,
                receive,
                send,
                status_code=403,
                content={
                    "error": "CSRF token not provided in header",
                    "code": "csrf_token_not_provided",
                },
            )
            return

        if not secrets.compare_digest(csrf_cookie, csrf_header):
            await _send_json(
                scope,
                receive,
                send,
                status_code=403,
                content={"error": "CSRF token mismatch", "code": "csrf_token_mismatch"},
            )
            return

        await self.app(scope, receive, send)


class RequestSizeLimitMiddleware:
    """Limit request body size to prevent DoS attacks."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        self.app = app
        self.max_size = security_config.input_validation.max_request_size_mb * 1024 * 1024

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        content_length = _header_map(scope).get("content-length")
        if content_length:
            content_length_int = int(content_length)
            if content_length_int > self.max_size:
                await _send_json(
                    scope,
                    receive,
                    send,
                    status_code=413,
                    content={
                        "error": "Request body too large",
                        "code": "request_too_large",
                        "max_size_mb": self.max_size / (1024 * 1024),
                    },
                )
                return
        await self.app(scope, receive, send)


class MetricsAuthenticationMiddleware:
    """Protect metrics endpoint from unauthorized access."""

    def __init__(self, app: ASGIApp, security_config: SecurityConfig):
        self.app = app
        self.config = security_config.monitoring
        self.metrics_path = "/metrics"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path != self.metrics_path or not self.config.metrics_authentication_required:
            await self.app(scope, receive, send)
            return

        headers = _header_map(scope)
        client = scope.get("client")
        client_ip = client[0] if client else None
        if self.config.metrics_allowed_ips and client_ip not in self.config.metrics_allowed_ips:
            await _send_json(
                scope,
                receive,
                send,
                status_code=403,
                content={
                    "error": "Access to metrics endpoint forbidden",
                    "code": "metrics_access_forbidden",
                },
            )
            return
        if not headers.get("authorization"):
            await _send_json(
                scope,
                receive,
                send,
                status_code=401,
                content={
                    "error": "Authentication required for metrics endpoint",
                    "code": "metrics_auth_required",
                },
            )
            return
        await self.app(scope, receive, send)


class TrustedHostMiddleware:
    """Validate Host header to prevent host header injection attacks."""

    def __init__(self, app: ASGIApp, allowed_hosts: list[str]):
        self.app = app
        self.allowed_hosts = set(allowed_hosts)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        host = (_header_map(scope).get("host") or "").split(":")[0]
        if "*" not in self.allowed_hosts and host not in self.allowed_hosts:
            await _send_json(
                scope,
                receive,
                send,
                status_code=400,
                content={"error": "Invalid Host header", "code": "invalid_host"},
            )
            return
        await self.app(scope, receive, send)

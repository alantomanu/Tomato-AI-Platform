"""FastAPI middleware for correlation ID and tracing."""

from __future__ import annotations

import time
from typing import Any

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from observability.context import (
    clear_context,
    generate_correlation_id,
    set_correlation_id,
    set_request_id,
    set_span_id,
    set_trace_id,
)
from observability.logger import get_logger

logger = get_logger(__name__)


def _header_map(scope: Scope) -> dict[str, str]:
    headers: dict[str, str] = {}
    for key, value in scope.get("headers") or []:
        headers[key.decode("latin-1")] = value.decode("latin-1")
    return headers


class CorrelationMiddleware:
    """
    Middleware to handle correlation ID and tracing for all requests.

    Pure ASGI so SSE streams are not buffered by BaseHTTPMiddleware.
    """

    def __init__(self, app: ASGIApp, service_name: str = "unknown-service") -> None:
        self.app = app
        self.service_name = service_name

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        clear_context()
        headers = _header_map(scope)
        correlation_id = headers.get("x-correlation-id") or generate_correlation_id()
        set_correlation_id(correlation_id)

        trace_id = headers.get("x-trace-id") or correlation_id
        set_trace_id(trace_id)

        span_id = headers.get("x-span-id") or generate_correlation_id()
        set_span_id(span_id)

        request_id = headers.get("x-request-id", correlation_id)
        set_request_id(request_id)

        method = scope.get("method", "")
        path = scope.get("path", "")
        client = scope.get("client")
        client_host = client[0] if client else None
        query_string = (scope.get("query_string") or b"").decode("latin-1")

        start_time = time.time()
        log_request = logger.debug if path == "/v1/chat/completions" else logger.info
        log_request(
            "Request received",
            extra={
                "event_type": "request_received",
                "method": method,
                "path": path,
                "query_params": query_string,
                "client_host": client_host,
            },
        )

        status_code = 500

        async def send_with_correlation(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                response_headers = MutableHeaders(scope=message)
                response_headers["X-Correlation-ID"] = correlation_id
                response_headers["X-Trace-ID"] = trace_id
                response_headers["X-Span-ID"] = span_id
                response_headers["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_correlation)
            duration_sec = time.time() - start_time
            duration_ms = duration_sec * 1000
            log_request(
                "Request completed",
                extra={
                    "event_type": "request_completed",
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": round(duration_ms, 2),
                },
            )
            try:
                from observability.metrics import get_metrics_registry

                reg = get_metrics_registry()
                reg.track_request(path, method, status_code, duration_sec)
            except RuntimeError:
                pass
        except Exception as exc:
            duration_sec = time.time() - start_time
            duration_ms = duration_sec * 1000
            try:
                from observability.metrics import get_metrics_registry

                reg = get_metrics_registry()
                reg.track_request(path, method, 500, duration_sec)
                reg.track_error(path, method, type(exc).__name__)
            except RuntimeError:
                pass
            logger.error(
                "Request failed",
                extra={
                    "event_type": "request_failed",
                    "method": method,
                    "path": path,
                    "error": str(exc),
                    "error_type": type(exc).__name__,
                    "duration_ms": round(duration_ms, 2),
                },
                exc_info=True,
            )
            raise
        finally:
            clear_context()


class RequestLoggingMiddleware:
    """
    Middleware to log detailed request/response information.

    This is separate from CorrelationMiddleware to allow enabling/disabling
    detailed logging independently.
    """

    def __init__(
        self,
        app: ASGIApp,
        log_request_body: bool = False,
        log_response_body: bool = False,
        max_body_length: int = 1000,
    ) -> None:
        self.app = app
        self.log_request_body = log_request_body
        self.log_response_body = log_response_body
        self.max_body_length = max_body_length

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        extra: dict[str, Any] = {
            "event_type": "request_details",
            "method": scope.get("method"),
            "path": scope.get("path"),
            "headers": _header_map(scope),
        }
        logger.debug("Request details", extra=extra)
        await self.app(scope, receive, send)

"""FastAPI middleware for correlation ID and tracing."""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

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


class CorrelationMiddleware(BaseHTTPMiddleware):
    """
    Middleware to handle correlation ID and tracing for all requests.

    This middleware:
    1. Extracts or generates correlation_id from request headers
    2. Extracts or generates trace_id and span_id
    3. Sets these in context for use by loggers
    4. Adds them to response headers
    5. Logs request and response
    """

    def __init__(self, app: Any, service_name: str = "unknown-service") -> None:
        """
        Initialize middleware.

        Args:
            app: FastAPI application
            service_name: Name of the service
        """
        super().__init__(app)
        self.service_name = service_name

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request and response with correlation tracking.

        Args:
            request: Incoming request
            call_next: Next middleware or route handler

        Returns:
            Response with correlation headers
        """
        # Clear any existing context
        clear_context()

        # Extract or generate correlation_id
        correlation_id = request.headers.get("X-Correlation-ID")
        if not correlation_id:
            correlation_id = generate_correlation_id()
        set_correlation_id(correlation_id)

        # Extract or generate trace_id
        trace_id = request.headers.get("X-Trace-ID")
        if not trace_id:
            trace_id = correlation_id  # Use correlation_id as trace_id if not provided
        set_trace_id(trace_id)

        # Extract or generate span_id
        span_id = request.headers.get("X-Span-ID")
        if not span_id:
            span_id = generate_correlation_id()  # Generate new span for this request
        set_span_id(span_id)

        # Extract request_id (can be used for per-request tracking)
        request_id = request.headers.get("X-Request-ID", correlation_id)
        set_request_id(request_id)

        # Log incoming request
        start_time = time.time()
        logger.info(
            "Request received",
            extra={
                "event_type": "request_received",
                "method": request.method,
                "path": request.url.path,
                "query_params": str(request.query_params),
                "client_host": request.client.host if request.client else None,
            },
        )

        # Process request
        try:
            response = await call_next(request)
            duration_sec = time.time() - start_time
            duration_ms = duration_sec * 1000

            # Log response
            logger.info(
                "Request completed",
                extra={
                    "event_type": "request_completed",
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2),
                },
            )

            try:
                from observability.metrics import get_metrics_registry

                reg = get_metrics_registry()
                reg.track_request(
                    request.url.path,
                    request.method,
                    response.status_code,
                    duration_sec,
                )
            except RuntimeError:
                pass

            # Add correlation headers to response
            response.headers["X-Correlation-ID"] = correlation_id
            response.headers["X-Trace-ID"] = trace_id
            response.headers["X-Span-ID"] = span_id
            response.headers["X-Request-ID"] = request_id

            return response

        except Exception as exc:
            duration_sec = time.time() - start_time
            duration_ms = duration_sec * 1000

            try:
                from observability.metrics import get_metrics_registry

                reg = get_metrics_registry()
                reg.track_request(
                    request.url.path,
                    request.method,
                    500,
                    duration_sec,
                )
                reg.track_error(
                    request.url.path,
                    request.method,
                    type(exc).__name__,
                )
            except RuntimeError:
                pass

            # Log error
            logger.error(
                "Request failed",
                extra={
                    "event_type": "request_failed",
                    "method": request.method,
                    "path": request.url.path,
                    "error": str(exc),
                    "error_type": type(exc).__name__,
                    "duration_ms": round(duration_ms, 2),
                },
                exc_info=True,
            )

            raise

        finally:
            # Clear context after request
            clear_context()


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware to log detailed request/response information.

    This is separate from CorrelationMiddleware to allow enabling/disabling
    detailed logging independently.
    """

    def __init__(
        self,
        app: Any,
        log_request_body: bool = False,
        log_response_body: bool = False,
        max_body_length: int = 1000,
    ) -> None:
        """
        Initialize middleware.

        Args:
            app: FastAPI application
            log_request_body: Whether to log request body
            log_response_body: Whether to log response body
            max_body_length: Maximum body length to log
        """
        super().__init__(app)
        self.log_request_body = log_request_body
        self.log_response_body = log_response_body
        self.max_body_length = max_body_length

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request and log details.

        Args:
            request: Incoming request
            call_next: Next middleware or route handler

        Returns:
            Response
        """
        # Log request details
        extra: dict[str, Any] = {
            "event_type": "request_details",
            "method": request.method,
            "path": request.url.path,
            "headers": dict(request.headers),
        }

        if self.log_request_body:
            try:
                body = await request.body()
                if len(body) <= self.max_body_length:
                    extra["request_body"] = body.decode("utf-8")
                else:
                    extra["request_body"] = (
                        f"{body[:self.max_body_length].decode('utf-8')}... (truncated)"
                    )
            except Exception:
                extra["request_body"] = "<unable to decode>"

        logger.debug("Request details", extra=extra)

        # Process request
        response = await call_next(request)

        return response

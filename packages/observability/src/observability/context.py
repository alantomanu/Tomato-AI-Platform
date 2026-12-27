"""Context management for correlation IDs and request metadata."""

from __future__ import annotations

import contextvars
import uuid
from typing import Any

# Context variables for correlation and tracing
correlation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "correlation_id", default=None
)
trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "trace_id", default=None
)
span_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("span_id", default=None)
request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)
user_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("user_id", default=None)

# Additional context for business metadata
extra_context_var: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "extra_context", default=None
)


def get_correlation_id() -> str | None:
    """Get the current correlation ID from context."""
    return correlation_id_var.get()


def set_correlation_id(correlation_id: str) -> None:
    """Set the correlation ID in context."""
    correlation_id_var.set(correlation_id)


def generate_correlation_id() -> str:
    """Generate a new correlation ID."""
    return str(uuid.uuid4())


def get_trace_id() -> str | None:
    """Get the current trace ID from context."""
    return trace_id_var.get()


def set_trace_id(trace_id: str) -> None:
    """Set the trace ID in context."""
    trace_id_var.set(trace_id)


def get_span_id() -> str | None:
    """Get the current span ID from context."""
    return span_id_var.get()


def set_span_id(span_id: str) -> None:
    """Set the span ID in context."""
    span_id_var.set(span_id)


def get_request_id() -> str | None:
    """Get the current request ID from context."""
    return request_id_var.get()


def set_request_id(request_id: str) -> None:
    """Set the request ID in context."""
    request_id_var.set(request_id)


def get_user_id() -> str | None:
    """Get the current user ID from context."""
    return user_id_var.get()


def set_user_id(user_id: str) -> None:
    """Set the user ID in context."""
    user_id_var.set(user_id)


def get_extra_context() -> dict[str, Any]:
    """Get extra context dictionary."""
    return extra_context_var.get() or {}


def set_extra_context(context: dict[str, Any]) -> None:
    """Set extra context dictionary."""
    extra_context_var.set(context)


def update_extra_context(context: dict[str, Any]) -> None:
    """Update extra context dictionary (merge with existing)."""
    current = get_extra_context()
    updated = {**current, **context}
    set_extra_context(updated)


def clear_context() -> None:
    """Clear all context variables."""
    correlation_id_var.set(None)
    trace_id_var.set(None)
    span_id_var.set(None)
    request_id_var.set(None)
    user_id_var.set(None)
    extra_context_var.set({})


class LogContext:
    """
    Context manager for setting log context.

    Usage:
        with LogContext(correlation_id="abc123", user_id="user456"):
            logger.info("Processing request")
            # All logs within this context will include correlation_id and user_id
    """

    def __init__(
        self,
        correlation_id: str | None = None,
        trace_id: str | None = None,
        span_id: str | None = None,
        request_id: str | None = None,
        user_id: str | None = None,
        **extra: Any,
    ) -> None:
        """
        Initialize log context.

        Args:
            correlation_id: Correlation ID for cross-service tracking
            trace_id: Trace ID for distributed tracing
            span_id: Span ID for distributed tracing
            request_id: Request ID for single request tracking
            user_id: User ID for user-specific tracking
            **extra: Additional context fields
        """
        self.correlation_id = correlation_id
        self.trace_id = trace_id
        self.span_id = span_id
        self.request_id = request_id
        self.user_id = user_id
        self.extra = extra

        # Store previous values for restoration
        self._previous_correlation_id: str | None = None
        self._previous_trace_id: str | None = None
        self._previous_span_id: str | None = None
        self._previous_request_id: str | None = None
        self._previous_user_id: str | None = None
        self._previous_extra: dict[str, Any] = {}

    def __enter__(self) -> LogContext:
        """Enter context and set values."""
        # Save previous values
        self._previous_correlation_id = get_correlation_id()
        self._previous_trace_id = get_trace_id()
        self._previous_span_id = get_span_id()
        self._previous_request_id = get_request_id()
        self._previous_user_id = get_user_id()
        self._previous_extra = get_extra_context()

        # Set new values
        if self.correlation_id is not None:
            set_correlation_id(self.correlation_id)
        if self.trace_id is not None:
            set_trace_id(self.trace_id)
        if self.span_id is not None:
            set_span_id(self.span_id)
        if self.request_id is not None:
            set_request_id(self.request_id)
        if self.user_id is not None:
            set_user_id(self.user_id)
        if self.extra:
            update_extra_context(self.extra)

        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit context and restore previous values."""
        # Restore previous values
        if self._previous_correlation_id is not None:
            set_correlation_id(self._previous_correlation_id)
        else:
            correlation_id_var.set(None)

        if self._previous_trace_id is not None:
            set_trace_id(self._previous_trace_id)
        else:
            trace_id_var.set(None)

        if self._previous_span_id is not None:
            set_span_id(self._previous_span_id)
        else:
            span_id_var.set(None)

        if self._previous_request_id is not None:
            set_request_id(self._previous_request_id)
        else:
            request_id_var.set(None)

        if self._previous_user_id is not None:
            set_user_id(self._previous_user_id)
        else:
            user_id_var.set(None)

        set_extra_context(self._previous_extra)


def get_all_context() -> dict[str, Any]:
    """
    Get all context as a dictionary.

    Returns:
        Dictionary with all context values (excluding None values)
    """
    context: dict[str, Any] = {}

    correlation_id = get_correlation_id()
    if correlation_id is not None:
        context["correlation_id"] = correlation_id

    trace_id = get_trace_id()
    if trace_id is not None:
        context["trace_id"] = trace_id

    span_id = get_span_id()
    if span_id is not None:
        context["span_id"] = span_id

    request_id = get_request_id()
    if request_id is not None:
        context["request_id"] = request_id

    user_id = get_user_id()
    if user_id is not None:
        context["user_id"] = user_id

    extra = get_extra_context()
    if extra:
        context.update(extra)

    return context

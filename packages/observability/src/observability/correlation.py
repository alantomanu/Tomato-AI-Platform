"""
Correlation context for distributed tracing and request tracking.

Provides correlation ID and causation ID tracking across authentication flows,
enabling end-to-end traceability across API, worker, and event processing.
"""

import contextvars
import uuid
from dataclasses import dataclass
from typing import Optional

# Context variables for correlation tracking
_correlation_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "correlation_id", default=None
)
_causation_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "causation_id", default=None
)
_request_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "request_id", default=None
)


@dataclass(frozen=True)
class CorrelationContext:
    """
    Correlation context for tracking requests across boundaries.

    Attributes:
        correlation_id: Unique ID for the entire operation chain
        causation_id: ID of the immediate cause (previous event)
        request_id: ID of the initiating HTTP request
    """

    correlation_id: str
    causation_id: Optional[str] = None
    request_id: Optional[str] = None

    @staticmethod
    def generate_id() -> str:
        """Generate a new unique ID."""
        return str(uuid.uuid4())

    @staticmethod
    def current() -> "CorrelationContext":
        """
        Get current correlation context from context vars.

        If no context is set, creates a new one.
        """
        correlation_id = _correlation_id_var.get()
        if not correlation_id:
            correlation_id = CorrelationContext.generate_id()
            _correlation_id_var.set(correlation_id)

        return CorrelationContext(
            correlation_id=correlation_id,
            causation_id=_causation_id_var.get(),
            request_id=_request_id_var.get(),
        )

    @staticmethod
    def set_context(
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> "CorrelationContext":
        """
        Set correlation context explicitly.

        Args:
            correlation_id: Correlation ID (generates new if None)
            causation_id: Causation ID
            request_id: Request ID

        Returns:
            The created/updated correlation context
        """
        if not correlation_id:
            correlation_id = CorrelationContext.generate_id()

        _correlation_id_var.set(correlation_id)
        if causation_id:
            _causation_id_var.set(causation_id)
        if request_id:
            _request_id_var.set(request_id)

        return CorrelationContext(
            correlation_id=correlation_id,
            causation_id=causation_id,
            request_id=request_id,
        )

    @staticmethod
    def clear() -> None:
        """Clear all correlation context."""
        _correlation_id_var.set(None)
        _causation_id_var.set(None)
        _request_id_var.set(None)

    def with_causation(self, causation_id: str) -> "CorrelationContext":
        """
        Create new context with updated causation ID.

        Args:
            causation_id: New causation ID

        Returns:
            New correlation context
        """
        return CorrelationContext(
            correlation_id=self.correlation_id,
            causation_id=causation_id,
            request_id=self.request_id,
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for logging."""
        return {
            "correlation_id": self.correlation_id,
            "causation_id": self.causation_id,
            "request_id": self.request_id,
        }


def get_correlation_id() -> str:
    """
    Get current correlation ID.

    Returns:
        Current correlation ID, or generates new one if not set
    """
    return CorrelationContext.current().correlation_id


def get_causation_id() -> Optional[str]:
    """Get current causation ID."""
    return _causation_id_var.get()


def get_request_id() -> Optional[str]:
    """Get current request ID."""
    return _request_id_var.get()


def set_correlation_context(
    correlation_id: Optional[str] = None,
    causation_id: Optional[str] = None,
    request_id: Optional[str] = None,
) -> CorrelationContext:
    """
    Set correlation context.

    Convenience function that wraps CorrelationContext.set_context.
    """
    return CorrelationContext.set_context(
        correlation_id=correlation_id,
        causation_id=causation_id,
        request_id=request_id,
    )


__all__ = [
    "CorrelationContext",
    "get_correlation_id",
    "get_causation_id",
    "get_request_id",
    "set_correlation_context",
]

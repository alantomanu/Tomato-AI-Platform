"""Background worker health and readiness helpers."""

from __future__ import annotations

from datetime import UTC, datetime


def build_worker_status(service_name: str, environment: str) -> dict[str, str]:
    """Build worker readiness payload."""
    return {
        "status": "healthy",
        "service": service_name,
        "environment": environment,
        "event_consumers": "ready",
        "outbox_processing": "ready",
    }


def build_health_snapshot(service_name: str, environment: str) -> dict[str, str]:
    """Create a serializable status snapshot for logs and diagnostics."""
    status = build_worker_status(service_name=service_name, environment=environment)
    status["timestamp"] = datetime.now(UTC).isoformat()
    return status

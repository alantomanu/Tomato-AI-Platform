"""Shared helpers for OTLP export configuration (traces, logs, metrics)."""

from __future__ import annotations

import os

from observability.config import ObservabilitySettings


def resolve_otlp_http_endpoint(settings: ObservabilitySettings) -> str | None:
    """
    Return OTLP HTTP base URL (scheme://host:port, no path) when OTLP export should be active.

    Reads ``OTEL_EXPORTER_OTLP_ENDPOINT``, ``OTEL_EXPORTER_OTLP_TRACES_ENDPOINT``,
    ``settings.tracing_endpoint``, and ``settings.tracing_exporter``.
    """
    explicit = (
        os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
        or os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
        or ""
    ).strip()
    configured = (settings.tracing_endpoint or "").strip() or explicit
    use_otlp = settings.tracing_exporter == "otlp" or bool(explicit)
    if not use_otlp or not configured:
        return None
    base = configured.rstrip("/")
    for suffix in ("/v1/traces", "/v1/logs", "/v1/metrics"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    return base or None


def resolve_otlp_traces_endpoint(settings: ObservabilitySettings) -> str | None:
    """Full HTTP URL for trace export (``.../v1/traces``)."""
    traces = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "").strip()
    if traces:
        return traces
    base = resolve_otlp_http_endpoint(settings)
    return f"{base}/v1/traces" if base else None

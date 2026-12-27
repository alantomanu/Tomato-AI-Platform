"""OpenTelemetry log export to OTLP (Collector → Loki / other backends)."""

from __future__ import annotations

import logging
import os

from observability.config import ObservabilitySettings
from observability.otel_util import resolve_otlp_http_endpoint

logger = logging.getLogger(__name__)

_CONFIGURED = False


def setup_otlp_log_export(settings: ObservabilitySettings) -> None:
    """
    Attach an OTLP ``LoggingHandler`` so logs are also sent to the Collector.

    Active when tracing is enabled and an OTLP HTTP base URL is resolved (same rules as traces).
    Set ``OTEL_LOGS_EXPORTER=none`` to keep stdout-only logging while traces still use OTLP.
    """
    global _CONFIGURED
    if _CONFIGURED or not settings.tracing_enabled:
        return

    if os.environ.get("OTEL_LOGS_EXPORTER", "").strip().lower() in ("none", "false", "0"):
        return

    base = resolve_otlp_http_endpoint(settings)
    if not base:
        return

    logs_endpoint = (
        os.environ.get("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT", "").strip().rstrip("/")
        or f"{base}/v1/logs"
    )

    try:
        from opentelemetry._logs import set_logger_provider
        from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
        from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
        from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
        from opentelemetry.sdk.resources import Resource
    except ImportError as exc:  # pragma: no cover
        logger.warning("OTLP log export skipped (missing dependency): %s", exc)
        return

    resource = Resource.create(
        {
            "service.name": settings.service_name,
            "service.version": settings.service_version,
            "deployment.environment": settings.environment,
        }
    )

    timeout_raw = os.environ.get("OTEL_EXPORTER_OTLP_TIMEOUT", "10")
    try:
        timeout_s = float(timeout_raw)
    except ValueError:
        timeout_s = 10.0

    log_exporter = OTLPLogExporter(
        endpoint=logs_endpoint,
        timeout=timeout_s,
    )

    provider = LoggerProvider(resource=resource)
    provider.add_log_record_processor(BatchLogRecordProcessor(log_exporter))
    set_logger_provider(provider)

    handler = LoggingHandler(level=logging.INFO, logger_provider=provider)
    handler.set_name("otel_otlp")
    root = logging.getLogger()
    if not any(getattr(h, "name", None) == "otel_otlp" for h in root.handlers):
        root.addHandler(handler)

    _CONFIGURED = True
    logger.info(
        "OpenTelemetry log export enabled (OTLP HTTP)",
        extra={"otlp_logs_endpoint": logs_endpoint},
    )

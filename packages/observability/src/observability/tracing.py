"""OpenTelemetry tracing (FastAPI instrumentation and shared TracerProvider setup)."""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI

from observability.config import ObservabilitySettings
from observability.otel_util import resolve_otlp_traces_endpoint

logger = logging.getLogger(__name__)


def configure_tracer_provider(settings: ObservabilitySettings) -> None:
    """
    Install the global ``TracerProvider`` with OTLP HTTP or console export.

    Does not register framework instrumentation. Call once per process when
    tracing is enabled (API after guard, worker explicitly).
    """
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

    resource = Resource.create(
        {
            "service.name": settings.service_name,
            "service.version": settings.service_version,
            "deployment.environment": settings.environment,
        }
    )

    ratio = max(0.0, min(1.0, float(settings.tracing_sample_rate)))
    sampler = ParentBased(TraceIdRatioBased(ratio))
    provider = TracerProvider(resource=resource, sampler=sampler)

    trace_endpoint = resolve_otlp_traces_endpoint(settings)

    if trace_endpoint:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        # OTLP HTTP exporter (opentelemetry-exporter-otlp-proto-http) no longer accepts
        # ``insecure=``; use an ``http://`` traces URL for plaintext, or ``https://`` for TLS.
        timeout_raw = os.environ.get("OTEL_EXPORTER_OTLP_TIMEOUT", "10")
        try:
            timeout_s = float(timeout_raw)
        except ValueError:
            timeout_s = 10.0
        exporter = OTLPSpanExporter(
            endpoint=trace_endpoint,
            timeout=timeout_s,
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
        logger.info(
            "OpenTelemetry tracing enabled (OTLP HTTP)",
            extra={"trace_exporter": "otlp", "otlp_traces_endpoint": trace_endpoint},
        )
    elif settings.tracing_exporter == "otlp" and not trace_endpoint:
        logger.warning(
            "tracing_exporter=otlp but no OTLP endpoint; set OBSERVABILITY_TRACING_ENDPOINT "
            "or OTEL_EXPORTER_OTLP_ENDPOINT — falling back to console exporter"
        )
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    else:
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        logger.info(
            "OpenTelemetry tracing enabled (console exporter)",
            extra={"trace_exporter": settings.tracing_exporter},
        )

    trace.set_tracer_provider(provider)


def instrument_fastapi_tracing(app: FastAPI, settings: ObservabilitySettings) -> None:
    """
    Install OpenTelemetry trace provider and FastAPI auto-instrumentation.

    OTLP HTTP when a traces endpoint or OTLP base URL is configured (env or
    ``settings.tracing_endpoint`` with ``tracing_exporter=otlp``). Otherwise uses
    the console exporter for local debugging.
    """
    if not settings.tracing_enabled:
        logger.info("Distributed tracing disabled (tracing_enabled=false)")
        return

    configure_tracer_provider(settings)
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)

"""
Centralized observability and monitoring for Python services.

Provides structured logging, distributed tracing, metrics collection, and health checks.
"""

from observability.config import ObservabilitySettings
from observability.context import LogContext, get_correlation_id, set_correlation_id
from observability.logger import get_logger, setup_logging
from observability.otel_logs import setup_otlp_log_export
from observability.performance import (
    DatabaseQueryTimer,
    EventProcessingTimer,
    ExternalAPITimer,
    PerformanceTimer,
    WorkerJobTimer,
    log_performance_metrics,
    measure_async_performance,
    measure_function_performance,
    measure_sync_performance,
)
from observability.setup import setup_observability
from observability.trace_propagation import (
    envelope_trace_context,
    merge_active_otel_trace_into_event_envelope,
)
from observability.tracing import configure_tracer_provider, instrument_fastapi_tracing

__all__ = [
    "ObservabilitySettings",
    "LogContext",
    "get_correlation_id",
    "set_correlation_id",
    "get_logger",
    "setup_logging",
    "setup_observability",
    "configure_tracer_provider",
    "instrument_fastapi_tracing",
    "merge_active_otel_trace_into_event_envelope",
    "envelope_trace_context",
    "setup_otlp_log_export",
    # Performance monitoring
    "PerformanceTimer",
    "DatabaseQueryTimer",
    "ExternalAPITimer",
    "WorkerJobTimer",
    "EventProcessingTimer",
    "measure_sync_performance",
    "measure_async_performance",
    "measure_function_performance",
    "log_performance_metrics",
]

__version__ = "0.1.0"

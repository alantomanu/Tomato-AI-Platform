"""
Background-jobs worker entrypoint.

This module initializes the background worker with proper configuration validation,
dependency injection, observability, and fail-fast behavior.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from observability import (
    configure_tracer_provider,
    get_logger,
    setup_logging,
    setup_otlp_log_export,
)
from observability.config import LogFormat, LogLevel, ObservabilitySettings
from py_config import fail_fast_on_invalid_config

from worker.bootstrap.dependencies import build_container
from worker.bootstrap.job_runner import WorkerJobRunner
from worker.config.settings import load_settings
from worker.config.startup_requirements import validate_worker_serving_requirements
from worker.health.http_server import start_worker_health_server


def _promote_worker_scoped_aws_keys_for_boto() -> None:
    """
    boto3's default chain reads ``AWS_ACCESS_KEY_ID`` / ``AWS_SECRET_ACCESS_KEY``.
    Map optional ``WORKER_*`` aliases so a namespaced worker ``.env`` is not ignored.
    """
    if (os.getenv("AWS_ACCESS_KEY_ID") or "").strip():
        return
    ak = (os.getenv("WORKER_ACCESS_KEY_ID") or "").strip()
    sk = (os.getenv("WORKER_SECRET_ACCESS_KEY") or "").strip()
    if ak:
        os.environ["AWS_ACCESS_KEY_ID"] = ak
    if sk:
        os.environ["AWS_SECRET_ACCESS_KEY"] = sk


# Merge apps/worker/.env into os.environ so undeclared keys (e.g. AWS_*) are visible to boto3 —
# pydantic-settings only maps declared WORKER_* fields.
_worker_root = Path(__file__).resolve().parents[2]
_worker_dotenv = _worker_root / ".env"
try:
    load_dotenv(_worker_dotenv, override=False)
except UnicodeDecodeError as exc:
    raise RuntimeError(
        f"{_worker_dotenv} must be UTF-8 text (no UTF-16 / BOM). See apps/worker/.env.example."
    ) from exc

_promote_worker_scoped_aws_keys_for_boto()

# Configure basic logging before full observability setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """
    Start worker bootstrap and run the foundational job runner.

    This function:
    1. Loads and validates configuration (fail-fast if invalid)
    2. Sets up observability (structured logging, tracing, metrics)
    3. Builds dependency container
    4. Starts the worker job runner
    """
    # Load and validate configuration (fail-fast if invalid)
    logger.info("Loading and validating configuration...")
    settings = load_settings()

    logger.info("Validating integration requirements for serving...")
    validate_worker_serving_requirements(settings)

    # Additional validation with fail-fast behavior
    logger.info("Running startup validation checks...")
    fail_fast_on_invalid_config(settings, exit_on_failure=True)

    # Render free web services probe PORT. Bind before DB/Redis wiring so the
    # host health check can succeed while the worker finishes starting.
    start_worker_health_server(
        service_name=settings.service_name,
        environment=settings.environment,
        logger=logger,
    )

    # Setup observability (structured logging with correlation ID support)
    logger.info("Setting up observability...")
    obs_settings = ObservabilitySettings(
        service_name=settings.service_name,
        service_version=settings.service_version,
        environment=settings.environment,
        log_level=LogLevel(settings.logging.level.value),
        log_format=LogFormat.JSON if settings.logging.enable_json else LogFormat.TEXT,
        log_enable_correlation_id=settings.logging.enable_correlation_id,
        log_enable_trace_id=settings.logging.enable_trace_id,
        log_filter_sensitive_data=settings.logging.filter_sensitive_data,
        sensitive_keys=settings.logging.sensitive_keys,
        metrics_enabled=settings.observability.metrics_enabled,
        tracing_enabled=settings.observability.tracing_enabled,
        tracing_sample_rate=settings.observability.tracing_sample_rate,
        tracing_exporter=settings.observability.tracing_exporter,
        tracing_endpoint=settings.observability.tracing_endpoint,
    )
    setup_logging(obs_settings)
    setup_otlp_log_export(obs_settings)

    if settings.observability.tracing_enabled:
        configure_tracer_provider(obs_settings)

    # Get structured logger after setup
    structured_logger = get_logger("background_jobs")
    structured_logger.info(
        "Background jobs worker starting",
        extra={
            "event_type": "worker_starting",
            "service_name": settings.service_name,
            "environment": settings.environment,
        },
    )

    # Build dependency container
    structured_logger.info("Building dependency container...")
    container = build_container(settings)

    # Create and start the worker job runner
    structured_logger.info("Starting worker job runner...")
    runner = WorkerJobRunner(
        event_consumer=container.event_consumer,
        event_dispatcher=container.event_dispatcher,
        outbox_dispatcher=container.outbox_dispatcher,
        logger=structured_logger,
        service_name=settings.service_name,
        environment=settings.environment,
    )

    structured_logger.info(
        f"✅ Background worker initialized successfully (environment: {settings.environment})"
    )
    runner.run_forever()


if __name__ == "__main__":
    main()

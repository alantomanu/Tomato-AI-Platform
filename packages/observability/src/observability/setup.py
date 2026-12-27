"""Main setup function for observability."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI

from observability.config import ObservabilitySettings
from observability.health import HealthCheck, create_health_router
from observability.logger import get_logger, setup_logging
from observability.metrics import setup_metrics_registry
from observability.middleware import CorrelationMiddleware

logger = get_logger(__name__)


def setup_observability(
    app: FastAPI,
    service_name: str,
    service_version: str = "0.1.0",
    environment: str = "dev",
    enable_metrics: bool = True,
    enable_tracing: bool = True,
    enable_health_checks: bool = True,
    health_checks: list[HealthCheck] | None = None,
    settings: ObservabilitySettings | None = None,
) -> None:
    """
    Setup observability for a FastAPI application.

    This is the main entry point for adding observability to a service.
    It configures:
    - Structured logging
    - Correlation ID middleware
    - Metrics collection (HTTP counts are recorded in ``CorrelationMiddleware``)
    - Health check endpoints

    Distributed tracing is installed separately via ``instrument_fastapi_tracing``
    after all routes are registered (see ``apps/api`` ``create_app``).

    Args:
        app: FastAPI application instance
        service_name: Name of the service
        service_version: Version of the service
        environment: Environment (dev, qa, staging, prod)
        enable_metrics: Enable metrics collection
        enable_tracing: Enable distributed tracing
        enable_health_checks: Enable health check endpoints
        health_checks: List of health checks to register
        settings: Optional ObservabilitySettings (creates default if None)
    """
    # Create settings if not provided
    if settings is None:
        settings = ObservabilitySettings(
            service_name=service_name,
            service_version=service_version,
            environment=environment,
            metrics_enabled=enable_metrics,
            tracing_enabled=enable_tracing,
            health_check_enabled=enable_health_checks,
        )

    # Setup structured logging
    setup_logging(settings)
    logger.info(
        f"Observability initialized for {service_name} v{service_version}",
        extra={
            "event_type": "observability_initialized",
            "environment": environment,
            "metrics_enabled": enable_metrics,
            "tracing_enabled": enable_tracing,
            "health_checks_enabled": enable_health_checks,
        },
    )

    # Add correlation middleware
    app.add_middleware(CorrelationMiddleware, service_name=service_name)
    logger.info("Correlation middleware added")

    # Setup metrics if enabled
    if enable_metrics and settings.metrics_enabled:
        metrics_registry = setup_metrics_registry(service_name=service_name)
        logger.info(
            "Metrics registry initialized",
            extra={"metrics_port": settings.metrics_port},
        )

        # Add metrics endpoint
        from fastapi import Response

        @app.get("/metrics")
        async def metrics_endpoint() -> Response:
            """Prometheus metrics endpoint."""
            return Response(
                content=metrics_registry.get_metrics(),
                media_type=metrics_registry.get_content_type(),
            )

        logger.info("Metrics endpoint added: GET /metrics")

    # Setup health checks if enabled
    if enable_health_checks and settings.health_check_enabled:
        health_router = create_health_router(
            service_name=service_name,
            service_version=service_version,
            checks=health_checks or [],
        )
        app.include_router(health_router)
        logger.info("Health check endpoints added: GET /health, GET /ready, GET /ping")

    logger.info(
        f"Observability setup complete for {service_name}",
        extra={"event_type": "observability_setup_complete"},
    )

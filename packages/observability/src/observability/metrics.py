"""Metrics collection with Prometheus support."""

from __future__ import annotations

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from observability.logger import get_logger

logger = get_logger(__name__)


class MetricsRegistry:
    """
    Centralized metrics registry for collecting application metrics.

    Provides Prometheus-compatible metrics for:
    - HTTP requests (count, duration, errors)
    - Background jobs (processed, failed, retries)
    - Database operations
    - External service calls
    - Business metrics
    """

    def __init__(self, service_name: str = "unknown-service", registry: CollectorRegistry | None = None) -> None:
        """
        Initialize metrics registry.

        Args:
            service_name: Name of the service
            registry: Prometheus registry (creates new if None)
        """
        self.service_name = service_name
        self.registry = registry or CollectorRegistry()

        # HTTP Metrics
        self.http_requests_total = Counter(
            "http_requests_total",
            "Total HTTP requests",
            ["service", "method", "endpoint", "status_code"],
            registry=self.registry,
        )

        self.http_request_duration_seconds = Histogram(
            "http_request_duration_seconds",
            "HTTP request duration in seconds",
            ["service", "method", "endpoint"],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
            registry=self.registry,
        )

        self.http_errors_total = Counter(
            "http_errors_total",
            "Total HTTP errors",
            ["service", "method", "endpoint", "error_type"],
            registry=self.registry,
        )

        # Background Job Metrics
        self.jobs_processed_total = Counter(
            "jobs_processed_total",
            "Total background jobs processed",
            ["service", "job_type", "status"],
            registry=self.registry,
        )

        self.jobs_duration_seconds = Histogram(
            "jobs_duration_seconds",
            "Background job duration in seconds",
            ["service", "job_type"],
            buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0),
            registry=self.registry,
        )

        self.jobs_retry_total = Counter(
            "jobs_retry_total",
            "Total job retries",
            ["service", "job_type"],
            registry=self.registry,
        )

        self.jobs_queue_size = Gauge(
            "jobs_queue_size",
            "Current job queue size",
            ["service", "queue_name"],
            registry=self.registry,
        )

        # Outbox Metrics
        self.outbox_events_total = Counter(
            "outbox_events_total",
            "Total outbox events",
            ["service", "event_type", "status"],
            registry=self.registry,
        )

        self.outbox_pending_count = Gauge(
            "outbox_pending_count",
            "Number of pending outbox events",
            ["service"],
            registry=self.registry,
        )

        self.outbox_dispatch_duration_seconds = Histogram(
            "outbox_dispatch_duration_seconds",
            "Outbox dispatch duration in seconds",
            ["service"],
            buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 2.5, 5.0),
            registry=self.registry,
        )

        # Database Metrics
        self.db_operations_total = Counter(
            "db_operations_total",
            "Total database operations",
            ["service", "operation", "status"],
            registry=self.registry,
        )

        self.db_query_duration_seconds = Histogram(
            "db_query_duration_seconds",
            "Database query duration in seconds",
            ["service", "operation"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
            registry=self.registry,
        )

        self.db_connection_pool_size = Gauge(
            "db_connection_pool_size",
            "Database connection pool size",
            ["service", "state"],
            registry=self.registry,
        )

        # Auth Metrics
        self.auth_attempts_total = Counter(
            "auth_attempts_total",
            "Total authentication attempts",
            ["service", "method", "status"],
            registry=self.registry,
        )

        self.auth_token_refresh_total = Counter(
            "auth_token_refresh_total",
            "Total token refreshes",
            ["service", "status"],
            registry=self.registry,
        )

        self.active_sessions = Gauge(
            "active_sessions",
            "Number of active sessions",
            ["service"],
            registry=self.registry,
        )

        # External Service Metrics
        self.external_service_calls_total = Counter(
            "external_service_calls_total",
            "Total external service calls",
            ["service", "external_service", "operation", "status"],
            registry=self.registry,
        )

        self.external_service_duration_seconds = Histogram(
            "external_service_duration_seconds",
            "External service call duration in seconds",
            ["service", "external_service", "operation"],
            buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
            registry=self.registry,
        )

        # Messaging Metrics
        self.messages_published_total = Counter(
            "messages_published_total",
            "Total messages published",
            ["service", "channel", "status"],
            registry=self.registry,
        )

        self.messages_consumed_total = Counter(
            "messages_consumed_total",
            "Total messages consumed",
            ["service", "channel", "status"],
            registry=self.registry,
        )

        logger.info(f"Metrics registry initialized for service: {service_name}")

    # HTTP Tracking Methods

    def track_request(
        self, endpoint: str, method: str, status_code: int, duration: float
    ) -> None:
        """
        Track HTTP request.

        Args:
            endpoint: API endpoint
            method: HTTP method
            status_code: Response status code
            duration: Request duration in seconds
        """
        self.http_requests_total.labels(
            service=self.service_name,
            method=method,
            endpoint=endpoint,
            status_code=status_code,
        ).inc()

        self.http_request_duration_seconds.labels(
            service=self.service_name,
            method=method,
            endpoint=endpoint,
        ).observe(duration)

    def track_error(
        self, endpoint: str, method: str, error_type: str
    ) -> None:
        """
        Track HTTP error.

        Args:
            endpoint: API endpoint
            method: HTTP method
            error_type: Type of error
        """
        self.http_errors_total.labels(
            service=self.service_name,
            method=method,
            endpoint=endpoint,
            error_type=error_type,
        ).inc()

    # Job Tracking Methods

    def track_job_completed(self, job_type: str, duration: float, status: str = "success") -> None:
        """
        Track completed background job.

        Args:
            job_type: Type of job
            duration: Job duration in seconds
            status: Job status (success or failure)
        """
        self.jobs_processed_total.labels(
            service=self.service_name,
            job_type=job_type,
            status=status,
        ).inc()

        self.jobs_duration_seconds.labels(
            service=self.service_name,
            job_type=job_type,
        ).observe(duration)

    def track_job_retry(self, job_type: str) -> None:
        """
        Track job retry.

        Args:
            job_type: Type of job
        """
        self.jobs_retry_total.labels(
            service=self.service_name,
            job_type=job_type,
        ).inc()

    def set_queue_size(self, queue_name: str, size: int) -> None:
        """
        Set current queue size.

        Args:
            queue_name: Name of the queue
            size: Current queue size
        """
        self.jobs_queue_size.labels(
            service=self.service_name,
            queue_name=queue_name,
        ).set(size)

    # Outbox Tracking Methods

    def track_outbox_event(self, event_type: str, status: str) -> None:
        """
        Track outbox event.

        Args:
            event_type: Type of event
            status: Event status (pending, dispatched, failed)
        """
        self.outbox_events_total.labels(
            service=self.service_name,
            event_type=event_type,
            status=status,
        ).inc()

    def set_outbox_pending_count(self, count: int) -> None:
        """
        Set number of pending outbox events.

        Args:
            count: Number of pending events
        """
        self.outbox_pending_count.labels(service=self.service_name).set(count)

    def track_outbox_dispatch(self, duration: float) -> None:
        """
        Track outbox dispatch duration.

        Args:
            duration: Dispatch duration in seconds
        """
        self.outbox_dispatch_duration_seconds.labels(service=self.service_name).observe(duration)

    # Database Tracking Methods

    def track_db_operation(self, operation: str, duration: float, status: str = "success") -> None:
        """
        Track database operation.

        Args:
            operation: Type of operation (select, insert, update, delete)
            duration: Operation duration in seconds
            status: Operation status
        """
        self.db_operations_total.labels(
            service=self.service_name,
            operation=operation,
            status=status,
        ).inc()

        self.db_query_duration_seconds.labels(
            service=self.service_name,
            operation=operation,
        ).observe(duration)

    def set_db_pool_size(self, checked_out: int, checked_in: int, overflow: int = 0) -> None:
        """
        Set database connection pool metrics.

        Args:
            checked_out: Number of checked out connections
            checked_in: Number of checked in connections
            overflow: Number of overflow connections
        """
        self.db_connection_pool_size.labels(
            service=self.service_name, state="checked_out"
        ).set(checked_out)
        self.db_connection_pool_size.labels(
            service=self.service_name, state="checked_in"
        ).set(checked_in)
        self.db_connection_pool_size.labels(
            service=self.service_name, state="overflow"
        ).set(overflow)

    # Auth Tracking Methods

    def track_auth_attempt(self, method: str, status: str) -> None:
        """
        Track authentication attempt.

        Args:
            method: Auth method (magic_link, jwt, etc.)
            status: Auth status (success, failure)
        """
        self.auth_attempts_total.labels(
            service=self.service_name,
            method=method,
            status=status,
        ).inc()

    def track_token_refresh(self, status: str) -> None:
        """
        Track token refresh.

        Args:
            status: Refresh status (success, failure)
        """
        self.auth_token_refresh_total.labels(
            service=self.service_name,
            status=status,
        ).inc()

    def set_active_sessions(self, count: int) -> None:
        """
        Set number of active sessions.

        Args:
            count: Number of active sessions
        """
        self.active_sessions.labels(service=self.service_name).set(count)

    # External Service Tracking Methods

    def track_external_call(
        self, external_service: str, operation: str, duration: float, status: str = "success"
    ) -> None:
        """
        Track external service call.

        Args:
            external_service: Name of external service
            operation: Operation performed
            duration: Call duration in seconds
            status: Call status
        """
        self.external_service_calls_total.labels(
            service=self.service_name,
            external_service=external_service,
            operation=operation,
            status=status,
        ).inc()

        self.external_service_duration_seconds.labels(
            service=self.service_name,
            external_service=external_service,
            operation=operation,
        ).observe(duration)

    # Messaging Tracking Methods

    def track_message_published(self, channel: str, status: str = "success") -> None:
        """
        Track message published.

        Args:
            channel: Message channel
            status: Publish status
        """
        self.messages_published_total.labels(
            service=self.service_name,
            channel=channel,
            status=status,
        ).inc()

    def track_message_consumed(self, channel: str, status: str = "success") -> None:
        """
        Track message consumed.

        Args:
            channel: Message channel
            status: Consumption status
        """
        self.messages_consumed_total.labels(
            service=self.service_name,
            channel=channel,
            status=status,
        ).inc()

    # Custom Metrics

    def increment_counter(self, name: str, labels: dict[str, str] | None = None) -> None:
        """
        Increment a custom counter.

        Args:
            name: Counter name
            labels: Label dictionary
        """
        # Note: This requires counters to be pre-registered
        # For custom metrics, use the registry directly
        pass

    def get_metrics(self) -> bytes:
        """
        Get metrics in Prometheus format.

        Returns:
            Metrics in Prometheus text format
        """
        return generate_latest(self.registry)

    def get_content_type(self) -> str:
        """
        Get content type for metrics endpoint.

        Returns:
            Content type string
        """
        return CONTENT_TYPE_LATEST


# Global registry instance
_metrics_registry: MetricsRegistry | None = None


def get_metrics_registry() -> MetricsRegistry:
    """
    Get the global metrics registry.

    Returns:
        Global MetricsRegistry instance
    """
    global _metrics_registry
    if _metrics_registry is None:
        raise RuntimeError(
            "Metrics registry not initialized. Call setup_metrics_registry() first."
        )
    return _metrics_registry


def setup_metrics_registry(service_name: str) -> MetricsRegistry:
    """
    Setup and initialize the global metrics registry.

    Args:
        service_name: Name of the service

    Returns:
        Initialized MetricsRegistry
    """
    global _metrics_registry
    _metrics_registry = MetricsRegistry(service_name=service_name)
    return _metrics_registry

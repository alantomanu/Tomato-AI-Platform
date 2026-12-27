"""
Performance-specific observability utilities.

Provides:
- Performance metric collection
- Request timing decorators
- Database query timing
- External API timing
- Worker job timing
- Performance log formatters
"""

import asyncio
import functools
import time
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from typing import Any, Callable, Optional, TypeVar

from observability.context import get_correlation_id
from observability.logger import get_logger

logger = get_logger(__name__)

# Type variable for decorators
F = TypeVar("F", bound=Callable[..., Any])


class PerformanceTimer:
    """Timer for measuring operation duration."""

    def __init__(self, operation_name: str, correlation_id: Optional[str] = None):
        self.operation_name = operation_name
        self.correlation_id = correlation_id or get_correlation_id()
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.duration_ms: Optional[float] = None
        self.metadata: dict[str, Any] = {}

    def start(self) -> None:
        """Start the timer."""
        self.start_time = time.perf_counter()
        logger.debug(
            f"Performance timer started: {self.operation_name}",
            extra={
                "correlation_id": self.correlation_id,
                "operation": self.operation_name,
                "event_type": "performance_timer_start",
            },
        )

    def stop(self) -> float:
        """Stop the timer and return duration in milliseconds."""
        if self.start_time is None:
            raise RuntimeError("Timer not started")

        self.end_time = time.perf_counter()
        self.duration_ms = (self.end_time - self.start_time) * 1000

        logger.info(
            f"Performance timer stopped: {self.operation_name}",
            extra={
                "correlation_id": self.correlation_id,
                "operation": self.operation_name,
                "duration_ms": self.duration_ms,
                "event_type": "performance_timer_stop",
                **self.metadata,
            },
        )

        return self.duration_ms

    def add_metadata(self, key: str, value: Any) -> None:
        """Add metadata to be logged with timing."""
        self.metadata[key] = value


@contextmanager
def measure_sync_performance(
    operation_name: str, correlation_id: Optional[str] = None, **metadata: Any
):
    """
    Context manager for measuring synchronous operation performance.

    Usage:
        with measure_sync_performance("database_query", query_type="select"):
            result = db.execute(query)
    """
    timer = PerformanceTimer(operation_name, correlation_id)
    for key, value in metadata.items():
        timer.add_metadata(key, value)

    timer.start()
    try:
        yield timer
    finally:
        timer.stop()


@asynccontextmanager
async def measure_async_performance(
    operation_name: str, correlation_id: Optional[str] = None, **metadata: Any
):
    """
    Async context manager for measuring asynchronous operation performance.

    Usage:
        async with measure_async_performance("api_request", endpoint="/users"):
            result = await api_client.get_users()
    """
    timer = PerformanceTimer(operation_name, correlation_id)
    for key, value in metadata.items():
        timer.add_metadata(key, value)

    timer.start()
    try:
        yield timer
    finally:
        timer.stop()


def measure_function_performance(operation_name: Optional[str] = None):
    """
    Decorator for measuring function execution time.

    Usage:
        @measure_function_performance("process_webhook")
        def process_webhook(payload: dict) -> None:
            ...

        @measure_function_performance()
        async def process_event(event: Event) -> None:
            ...
    """

    def decorator(func: F) -> F:
        op_name = operation_name or func.__name__

        if asyncio.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                async with measure_async_performance(op_name):
                    return await func(*args, **kwargs)

            return async_wrapper  # type: ignore

        else:

            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                with measure_sync_performance(op_name):
                    return func(*args, **kwargs)

            return sync_wrapper  # type: ignore

    return decorator


class DatabaseQueryTimer:
    """Specialized timer for database queries."""

    def __init__(self, query_type: str, table: Optional[str] = None):
        self.query_type = query_type
        self.table = table
        self.correlation_id = get_correlation_id()
        self.start_time: Optional[float] = None
        self.duration_ms: Optional[float] = None
        self.row_count: Optional[int] = None

    @contextmanager
    def measure(self):
        """Measure query execution."""
        self.start_time = time.perf_counter()
        try:
            yield self
        finally:
            end_time = time.perf_counter()
            self.duration_ms = (end_time - self.start_time) * 1000

            logger.info(
                f"Database query completed: {self.query_type}",
                extra={
                    "correlation_id": self.correlation_id,
                    "query_type": self.query_type,
                    "table": self.table,
                    "duration_ms": self.duration_ms,
                    "row_count": self.row_count,
                    "event_type": "database_query_performance",
                },
            )

    def set_row_count(self, count: int) -> None:
        """Set the number of rows affected/returned."""
        self.row_count = count


class ExternalAPITimer:
    """Specialized timer for external API calls."""

    def __init__(self, service: str, endpoint: str, method: str = "GET"):
        self.service = service
        self.endpoint = endpoint
        self.method = method
        self.correlation_id = get_correlation_id()
        self.start_time: Optional[float] = None
        self.duration_ms: Optional[float] = None
        self.status_code: Optional[int] = None
        self.error: Optional[str] = None

    @asynccontextmanager
    async def measure(self):
        """Measure API call."""
        self.start_time = time.perf_counter()
        try:
            yield self
        finally:
            end_time = time.perf_counter()
            self.duration_ms = (end_time - self.start_time) * 1000

            log_level = "info" if self.status_code and self.status_code < 400 else "warning"

            getattr(logger, log_level)(
                f"External API call completed: {self.service} {self.method} {self.endpoint}",
                extra={
                    "correlation_id": self.correlation_id,
                    "service": self.service,
                    "endpoint": self.endpoint,
                    "method": self.method,
                    "duration_ms": self.duration_ms,
                    "status_code": self.status_code,
                    "error": self.error,
                    "event_type": "external_api_performance",
                },
            )

    def set_response(self, status_code: int) -> None:
        """Set response status code."""
        self.status_code = status_code

    def set_error(self, error: str) -> None:
        """Set error message."""
        self.error = error


class WorkerJobTimer:
    """Specialized timer for worker job processing."""

    def __init__(self, job_type: str, job_id: str):
        self.job_type = job_type
        self.job_id = job_id
        self.correlation_id = get_correlation_id()
        self.start_time: Optional[float] = None
        self.duration_ms: Optional[float] = None
        self.success: bool = False
        self.retry_count: int = 0
        self.error: Optional[str] = None

    @asynccontextmanager
    async def measure(self):
        """Measure job processing."""
        self.start_time = time.perf_counter()

        logger.info(
            f"Worker job started: {self.job_type}",
            extra={
                "correlation_id": self.correlation_id,
                "job_type": self.job_type,
                "job_id": self.job_id,
                "event_type": "worker_job_start",
            },
        )

        try:
            yield self
            self.success = True
        except Exception as e:
            self.error = str(e)
            raise
        finally:
            end_time = time.perf_counter()
            self.duration_ms = (end_time - self.start_time) * 1000

            log_level = "info" if self.success else "error"

            getattr(logger, log_level)(
                f"Worker job completed: {self.job_type}",
                extra={
                    "correlation_id": self.correlation_id,
                    "job_type": self.job_type,
                    "job_id": self.job_id,
                    "duration_ms": self.duration_ms,
                    "success": self.success,
                    "retry_count": self.retry_count,
                    "error": self.error,
                    "event_type": "worker_job_complete",
                },
            )

    def set_retry_count(self, count: int) -> None:
        """Set retry count."""
        self.retry_count = count


class EventProcessingTimer:
    """Specialized timer for event processing."""

    def __init__(self, event_type: str, event_id: str):
        self.event_type = event_type
        self.event_id = event_id
        self.correlation_id = get_correlation_id()
        self.created_at: Optional[datetime] = None
        self.start_time: Optional[float] = None
        self.duration_ms: Optional[float] = None
        self.end_to_end_latency_ms: Optional[float] = None
        self.success: bool = False

    def set_event_created_at(self, created_at: datetime) -> None:
        """Set when the event was originally created."""
        self.created_at = created_at

    @asynccontextmanager
    async def measure(self):
        """Measure event processing."""
        self.start_time = time.perf_counter()

        # Calculate end-to-end latency if we know when event was created
        if self.created_at:
            now = datetime.utcnow()
            self.end_to_end_latency_ms = (now - self.created_at).total_seconds() * 1000

        logger.info(
            f"Event processing started: {self.event_type}",
            extra={
                "correlation_id": self.correlation_id,
                "event_type": self.event_type,
                "event_id": self.event_id,
                "end_to_end_latency_ms": self.end_to_end_latency_ms,
                "event_processing_stage": "start",
            },
        )

        try:
            yield self
            self.success = True
        finally:
            end_time = time.perf_counter()
            self.duration_ms = (end_time - self.start_time) * 1000

            logger.info(
                f"Event processing completed: {self.event_type}",
                extra={
                    "correlation_id": self.correlation_id,
                    "event_type": self.event_type,
                    "event_id": self.event_id,
                    "processing_duration_ms": self.duration_ms,
                    "end_to_end_latency_ms": self.end_to_end_latency_ms,
                    "success": self.success,
                    "event_processing_stage": "complete",
                },
            )


def log_performance_metrics(
    operation: str,
    duration_ms: float,
    success: bool = True,
    **metadata: Any,
) -> None:
    """
    Log performance metrics in a standardized format.

    Usage:
        log_performance_metrics(
            operation="calculate_readiness",
            duration_ms=245.3,
            success=True,
            platform_user_id="user-123",
            score=85.5,
        )
    """
    log_level = "info" if success else "warning"

    getattr(logger, log_level)(
        f"Performance metric: {operation}",
        extra={
            "correlation_id": get_correlation_id(),
            "operation": operation,
            "duration_ms": duration_ms,
            "success": success,
            "event_type": "performance_metric",
            **metadata,
        },
    )


"""Health and readiness check system."""

from __future__ import annotations

import asyncio
import ssl
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from enum import Enum
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from observability.logger import get_logger

logger = get_logger(__name__)

_ASYNCPG_PREFIX = "postgresql+asyncpg://"
_SYNC_PREFIXES = (
    "postgres://",
    "postgresql://",
    "postgresql+psycopg://",
    "postgresql+psycopg2://",
)


def _to_async_engine_url(database_url: str) -> str:
    """Rewrite hosted Postgres URLs so SQLAlchemy loads asyncpg, not psycopg2."""
    raw = (database_url or "").strip()
    if raw.startswith(_ASYNCPG_PREFIX):
        return raw
    for prefix in _SYNC_PREFIXES:
        if raw.startswith(prefix):
            return _ASYNCPG_PREFIX + raw[len(prefix) :]
    return raw


class HealthStatus(str, Enum):
    """Health check status."""

    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"


class CheckResult(BaseModel):
    """Result of a single health check."""

    name: str
    status: HealthStatus
    message: str | None = None
    details: dict[str, Any] | None = None
    duration_ms: float | None = None


class HealthCheckResponse(BaseModel):
    """Overall health check response."""

    status: HealthStatus
    checks: list[CheckResult]
    service_name: str
    version: str


class HealthCheck(ABC):
    """
    Abstract base class for health checks.

    Implement this interface for each dependency that needs health monitoring.
    """

    def __init__(self, name: str, timeout_seconds: float = 5.0) -> None:
        """
        Initialize health check.

        Args:
            name: Name of the check
            timeout_seconds: Timeout for the check
        """
        self.name = name
        self.timeout_seconds = timeout_seconds

    @abstractmethod
    async def check(self) -> CheckResult:
        """
        Perform the health check.

        Returns:
            CheckResult with status and details
        """
        pass

    async def run_with_timeout(self) -> CheckResult:
        """
        Run check with timeout.

        Returns:
            CheckResult, or UNHEALTHY if timeout
        """
        import time

        start_time = time.time()

        try:
            result = await asyncio.wait_for(
                self.check(),
                timeout=self.timeout_seconds,
            )
            duration_ms = (time.time() - start_time) * 1000
            result.duration_ms = round(duration_ms, 2)
            return result
        except asyncio.TimeoutError:
            duration_ms = (time.time() - start_time) * 1000
            logger.warning(f"Health check '{self.name}' timed out after {self.timeout_seconds}s")
            return CheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Check timed out after {self.timeout_seconds}s",
                duration_ms=round(duration_ms, 2),
            )
        except Exception as exc:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                f"Health check '{self.name}' failed with error: {exc}",
                exc_info=True,
            )
            return CheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Check failed: {str(exc)}",
                duration_ms=round(duration_ms, 2),
            )


class DatabaseCheck(HealthCheck):
    """Health check for database connectivity."""

    def __init__(
        self,
        database_url: str,
        name: str = "database",
        timeout_seconds: float = 5.0,
        enable_ssl: bool = False,
    ) -> None:
        """
        Initialize database check.

        Args:
            database_url: Database connection URL
            name: Name of the check
            timeout_seconds: Timeout for the check
            enable_ssl: Whether to require TLS for the probe connection
        """
        super().__init__(name, timeout_seconds)
        self.database_url = database_url
        self.enable_ssl = enable_ssl

    async def check(self) -> CheckResult:
        """
        Check database connectivity.

        Returns:
            CheckResult with database status
        """
        try:
            from sqlalchemy import text
            from sqlalchemy.ext.asyncio import create_async_engine

            connect_args: dict[str, Any] = {}
            if self.enable_ssl:
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
                connect_args["ssl"] = ssl_context

            engine = create_async_engine(
                _to_async_engine_url(self.database_url),
                pool_pre_ping=True,
                pool_size=1,
                max_overflow=0,
                connect_args=connect_args,
            )
            try:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
            finally:
                await engine.dispose()

            return CheckResult(
                name=self.name,
                status=HealthStatus.HEALTHY,
                message="Database connection successful",
            )

        except Exception as exc:
            logger.error(f"Database health check failed: {exc}", exc_info=True)
            return CheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Database connection failed: {str(exc)}",
            )


class RedisCheck(HealthCheck):
    """Health check for Redis connectivity."""

    def __init__(
        self,
        redis_url: str,
        name: str = "redis",
        timeout_seconds: float = 5.0,
    ) -> None:
        """
        Initialize Redis check.

        Args:
            redis_url: Redis connection URL
            name: Name of the check
            timeout_seconds: Timeout for the check
        """
        super().__init__(name, timeout_seconds)
        self.redis_url = redis_url

    async def check(self) -> CheckResult:
        """
        Check Redis connectivity.

        Returns:
            CheckResult with Redis status
        """
        try:
            import redis.asyncio as aioredis

            # Create Redis client for health check
            redis_client = await aioredis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )

            # Try to ping
            await redis_client.ping()
            await redis_client.close()

            return CheckResult(
                name=self.name,
                status=HealthStatus.HEALTHY,
                message="Redis connection successful",
            )

        except Exception as exc:
            logger.error(f"Redis health check failed: {exc}", exc_info=True)
            return CheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Redis connection failed: {str(exc)}",
            )


class CustomCheck(HealthCheck):
    """Custom health check using a provided async function."""

    def __init__(
        self,
        name: str,
        check_func: Callable[[], Awaitable[bool]],
        timeout_seconds: float = 5.0,
    ) -> None:
        """
        Initialize custom check.

        Args:
            name: Name of the check
            check_func: Async function that returns True if healthy
            timeout_seconds: Timeout for the check
        """
        super().__init__(name, timeout_seconds)
        self.check_func = check_func

    async def check(self) -> CheckResult:
        """
        Run custom check function.

        Returns:
            CheckResult with custom check status
        """
        try:
            is_healthy = await self.check_func()

            if is_healthy:
                return CheckResult(
                    name=self.name,
                    status=HealthStatus.HEALTHY,
                    message="Check passed",
                )
            else:
                return CheckResult(
                    name=self.name,
                    status=HealthStatus.UNHEALTHY,
                    message="Check failed",
                )

        except Exception as exc:
            logger.error(f"Custom health check '{self.name}' failed: {exc}", exc_info=True)
            return CheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Check failed: {str(exc)}",
            )


class HealthCheckManager:
    """
    Manages health checks for the service.

    Coordinates multiple health checks and provides overall health status.
    """

    def __init__(
        self,
        service_name: str,
        service_version: str,
        checks: list[HealthCheck] | None = None,
    ) -> None:
        """
        Initialize health check manager.

        Args:
            service_name: Name of the service
            service_version: Version of the service
            checks: List of health checks to run
        """
        self.service_name = service_name
        self.service_version = service_version
        self.checks = checks or []

    def add_check(self, check: HealthCheck) -> None:
        """
        Add a health check.

        Args:
            check: Health check to add
        """
        self.checks.append(check)

    async def run_checks(self) -> HealthCheckResponse:
        """
        Run all health checks.

        Returns:
            HealthCheckResponse with overall status
        """
        logger.debug(f"Running {len(self.checks)} health checks")

        # Run all checks concurrently
        check_results = await asyncio.gather(
            *[check.run_with_timeout() for check in self.checks],
            return_exceptions=False,
        )

        # Determine overall status
        overall_status = HealthStatus.HEALTHY

        for result in check_results:
            if result.status == HealthStatus.UNHEALTHY:
                overall_status = HealthStatus.UNHEALTHY
                break
            elif result.status == HealthStatus.DEGRADED:
                overall_status = HealthStatus.DEGRADED

        logger.info(
            f"Health check completed: {overall_status}",
            extra={
                "event_type": "health_check_completed",
                "status": overall_status,
                "checks_run": len(check_results),
            },
        )

        return HealthCheckResponse(
            status=overall_status,
            checks=check_results,
            service_name=self.service_name,
            version=self.service_version,
        )

    async def is_healthy(self) -> bool:
        """
        Quick check if service is healthy.

        Returns:
            True if healthy, False otherwise
        """
        response = await self.run_checks()
        return response.status == HealthStatus.HEALTHY


def create_health_router(
    service_name: str = "unknown-service",
    service_version: str = "0.1.0",
    checks: list[HealthCheck] | None = None,
) -> APIRouter:
    """
    Create FastAPI router with health check endpoints.

    Args:
        service_name: Name of the service
        service_version: Version of the service
        checks: List of health checks

    Returns:
        APIRouter with ``GET /health`` (liveness), ``GET /ready`` (readiness), ``GET /ping``
    """
    router = APIRouter(tags=["health"])
    manager = HealthCheckManager(
        service_name=service_name,
        service_version=service_version,
        checks=checks or [],
    )

    @router.get("/health", response_model=HealthCheckResponse)
    async def health_check() -> HealthCheckResponse:
        """
        Liveness probe — process is up.

        Does not hit Postgres/Redis so orchestrators can detect deadlocks without
        flapping when a dependency is briefly unavailable.
        """
        return HealthCheckResponse(
            status=HealthStatus.HEALTHY,
            checks=[
                CheckResult(
                    name="process",
                    status=HealthStatus.HEALTHY,
                    message="Service process is running",
                )
            ],
            service_name=service_name,
            version=service_version,
        )

    @router.get("/ready", response_model=HealthCheckResponse)
    async def readiness_check() -> HealthCheckResponse:
        """
        Readiness probe — critical dependencies when configured.

        Use this (not ``/health``) for Kubernetes ``readinessProbe`` when DB/Redis
        checks are enabled. With no checks configured, returns healthy (e.g. tests).
        """
        if not manager.checks:
            return HealthCheckResponse(
                status=HealthStatus.HEALTHY,
                checks=[
                    CheckResult(
                        name="dependencies",
                        status=HealthStatus.HEALTHY,
                        message="No dependency probes configured",
                    )
                ],
                service_name=service_name,
                version=service_version,
            )
        return await manager.run_checks()

    @router.get("/ping")
    async def ping() -> dict[str, str]:
        """
        Simple ping endpoint without dependency checks.

        Useful for basic liveness checks.
        """
        return {"status": "ok", "service": service_name}

    return router

"""Smoke tests for background-jobs scaffold."""

from logging import Logger

from worker.bootstrap.dependencies import build_container
from worker.bootstrap.job_runner import WorkerJobRunner
from worker.config.settings import ServiceSettings
from worker.health.status import build_health_snapshot


class _NoopLogger(Logger):
    def __init__(self) -> None:
        super().__init__(name="test")


def test_worker_container_builds_dependencies() -> None:
    settings = ServiceSettings.model_validate(
        {
            "environment": "test",
            "features": {"enable_email_notifications": False},
            "database_url": "postgresql+asyncpg://test:test@localhost:5432/fsdp_platform",
            "redis_url": "redis://localhost:6379/0",
            "messaging": {
                "redis_url": "redis://localhost:6379/0",
                "event_bus_dsn": "redis://localhost:6379/1",
                "outbox_poll_interval_seconds": 3.5,
            },
        }
    )
    container = build_container(settings)

    runner = WorkerJobRunner(
        event_consumer=container.event_consumer,
        event_dispatcher=container.event_dispatcher,
        outbox_dispatcher=container.outbox_dispatcher,
        logger=_NoopLogger(),
        service_name=settings.service_name,
        environment=settings.environment,
    )

    assert runner.service_name == "background-jobs"


def test_worker_health_snapshot_reports_readiness() -> None:
    status = build_health_snapshot(service_name="background-jobs", environment="test")

    assert status["status"] == "healthy"
    assert status["event_consumers"] == "ready"
    assert status["outbox_processing"] == "ready"

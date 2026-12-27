"""Functional worker tests for service health contract."""

import pytest

from worker.health.status import build_health_snapshot


@pytest.mark.functional
def test_worker_health_snapshot_contract() -> None:
    status = build_health_snapshot(service_name="background-jobs", environment="test")
    assert status["status"] == "healthy"
    assert status["event_consumers"] == "ready"
    assert status["outbox_processing"] == "ready"

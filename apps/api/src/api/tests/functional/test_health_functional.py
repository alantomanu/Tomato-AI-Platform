"""Functional API tests for basic readiness workflows."""

import pytest
from fastapi.testclient import TestClient

from api.bootstrap.app_factory import create_app
from api.bootstrap.dependencies import build_container
from api.tests.minimal_settings import sample_api_settings

pytestmark = pytest.mark.usefixtures("_minimal_api_load_settings_env")


def _build_test_client() -> TestClient:
    app = create_app(build_container(sample_api_settings()))
    return TestClient(app)


@pytest.mark.functional
def test_health_and_readiness_endpoints_are_available() -> None:
    client = _build_test_client()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "healthy"

    readiness = client.get("/api/v1")
    assert readiness.status_code == 200
    assert readiness.json()["status"] == "ready"

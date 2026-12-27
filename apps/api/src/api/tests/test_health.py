"""Smoke tests for backend-api scaffold."""

import pytest
from fastapi.testclient import TestClient

from api.bootstrap.app_factory import create_app
from api.bootstrap.dependencies import build_container
from api.tests import conftest as _api_tests_conftest  # noqa: F401
from api.tests.minimal_settings import sample_api_settings

# Depends on ``_minimal_api_load_settings_env`` from sibling ``conftest.py``.
assert hasattr(_api_tests_conftest, "_minimal_api_load_settings_env")

pytestmark = pytest.mark.usefixtures("_minimal_api_load_settings_env")


def _build_test_client() -> TestClient:
    app = create_app(build_container(sample_api_settings()))
    return TestClient(app)


def test_health_endpoint_returns_healthy() -> None:
    client = _build_test_client()
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    # GET /health is liveness (process only); dependency checks live on GET /ready.
    assert payload["status"] == "healthy"
    assert payload["service_name"] == "backend-api"
    checks = payload.get("checks")
    assert isinstance(checks, list)
    assert checks and checks[0].get("name") == "process"


def test_ready_endpoint_returns_healthy_when_no_dependency_checks() -> None:
    client = _build_test_client()
    response = client.get("/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    checks = payload.get("checks") or []
    assert checks and checks[0].get("name") == "dependencies"


def test_api_v1_placeholder_endpoint_exists() -> None:
    client = _build_test_client()
    response = client.get("/api/v1")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["version"] == "v1"

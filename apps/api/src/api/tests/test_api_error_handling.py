"""Tests for API error handling."""

import pytest
from fastapi.testclient import TestClient

from api.bootstrap.app_factory import create_app
from api.bootstrap.dependencies import build_container
from api.tests.minimal_settings import sample_api_settings

pytestmark = pytest.mark.usefixtures("_minimal_api_load_settings_env")


def _build_test_client() -> TestClient:
    app = create_app(build_container(sample_api_settings()))
    return TestClient(app)


def test_validation_error_returns_structured_response() -> None:
    """Test that validation errors return structured error responses."""
    client = _build_test_client()
    payload = {}

    response = client.post("/api/v1/auth/accept-invitation", json=payload)

    assert response.status_code == 422
    data = response.json()
    assert data["error_code"] == "VALIDATION_FAILED"
    assert "detail" in data
    assert "context" in data
    assert "validation_errors" in data["context"]


def test_error_response_includes_error_code_and_detail() -> None:
    """Test that all error responses include error_code and detail fields."""
    client = _build_test_client()
    payload = {"invalid": "data"}

    response = client.post("/api/v1/auth/accept-invitation", json=payload)

    data = response.json()
    assert "error_code" in data
    assert "detail" in data
    assert isinstance(data["error_code"], str)
    assert isinstance(data["detail"], str)


def test_error_messages_are_client_safe() -> None:
    """Test that error messages do not expose internal details on failed requests."""
    client = _build_test_client()
    response = client.post("/api/v1/auth/accept-invitation", json={})

    assert response.status_code == 422
    data = response.json()
    detail_lower = data["detail"].lower()
    assert "stack trace" not in detail_lower
    assert "exception" not in detail_lower
    assert "database" not in detail_lower
    assert "postgresql" not in detail_lower
    assert "sqlalchemy" not in detail_lower
    assert data["error_code"] == "VALIDATION_FAILED"

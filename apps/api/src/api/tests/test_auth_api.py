"""Smoke tests for backend-api browser auth routes (BFF → FastAPI)."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from application.dto.auth_dto import (
    LoginResponseDTO,
    MagicLinkResponseDTO,
    SessionDTO,
)
from fastapi.testclient import TestClient
from py_config import AuthSettings

from api.bootstrap.app_factory import create_app
from api.bootstrap.dependencies import BootstrapContainer
from api.config.settings import ServiceSettings
from api.tests.minimal_settings import sample_api_settings


@pytest.fixture
def settings() -> ServiceSettings:
    """Create test settings."""
    return sample_api_settings(
        auth=AuthSettings(
            jwt_secret_key="test-secret-key-for-testing-only-min-32-chars!!",
            jwt_algorithm="HS256",
            session_expiry_hours=24,
            magic_link_expiry_minutes=15,
            magic_link_base_url="http://localhost:3000/auth/verify",
        ),
    )


@pytest.fixture
def mock_container(settings: ServiceSettings) -> BootstrapContainer:
    """Create mock bootstrap container."""
    container = MagicMock()
    container.settings = settings

    now = datetime.utcnow()
    session_dto = SessionDTO(
        session_id="sess-test-1",
        user_id=str(uuid4()),
        email="admin@example.com",
        role="admin",
        display_name="Test Admin",
        created_at=now,
        expires_at=now + timedelta(hours=24),
        is_active=True,
    )
    magic_response = MagicLinkResponseDTO(
        message="If an account exists, a link was sent.",
        email="admin@example.com",
        expires_in_minutes=15,
    )
    login_response = LoginResponseDTO(
        session=session_dto,
        message="Login successful",
        access_token="jwt-test-token",
    )

    container.request_magic_link_use_case = MagicMock()
    container.request_magic_link_use_case.execute = AsyncMock(return_value=magic_response)

    container.verify_magic_link_use_case = MagicMock()
    container.verify_magic_link_use_case.execute = AsyncMock(return_value=login_response)

    container.logout_use_case = MagicMock()
    container.logout_use_case.execute = AsyncMock(return_value=None)

    container.get_current_session_use_case = MagicMock()
    container.get_current_session_use_case.execute = AsyncMock(return_value=session_dto)

    container.list_tenant_operator_browser_sessions_use_case = MagicMock()
    container.list_tenant_operator_browser_sessions_use_case.execute = AsyncMock(return_value=[])

    container.revoke_tenant_operator_browser_session_use_case = MagicMock()
    container.revoke_tenant_operator_browser_session_use_case.execute = AsyncMock(return_value=None)

    container.refresh_session_use_case = AsyncMock()
    container.token_service = MagicMock()
    container.event_publisher = AsyncMock()
    container.outbox_dispatcher = AsyncMock()

    return container


@pytest.fixture
def client(mock_container: BootstrapContainer) -> TestClient:
    """Create test client."""
    app = create_app(mock_container)
    return TestClient(app)


def test_auth_session_without_cookie_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/session")
    assert response.status_code == 401


def test_auth_session_with_cookie_returns_payload(client: TestClient) -> None:
    response = client.get("/api/v1/auth/session", cookies={"session_id": "sess-test-1"})
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "sess-test-1"
    assert data["email"] == "admin@example.com"
    assert data["is_active"] is True


def test_magic_link_request_route(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/magic-link/request",
        json={"email": "admin@example.com"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "message" in body
    assert body["email"] == "admin@example.com"
    assert body["expires_in_minutes"] == 15


def test_magic_link_verify_sets_session_cookie(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/magic-link/verify",
        json={"token": "one-time-token-placeholder"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Login successful"
    assert body["session"]["session_id"] == "sess-test-1"
    assert "session_id" in response.cookies


def test_health_check(client: TestClient) -> None:
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200


def test_api_root(client: TestClient) -> None:
    """Test API root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "backend-api"

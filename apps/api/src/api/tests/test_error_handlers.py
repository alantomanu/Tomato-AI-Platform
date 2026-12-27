"""Tests for backend-api exception handlers."""

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import ProgrammingError

from api.api.errors.handlers import register_api_exception_handlers
from api.bootstrap.postgres_schema_handlers import register_postgres_schema_exception_handlers


def _build_error_test_app() -> FastAPI:
    app = FastAPI()
    register_api_exception_handlers(app)
    register_postgres_schema_exception_handlers(app)

    @app.get("/raise-value-error")
    def raise_value_error() -> dict[str, str]:
        raise ValueError("bad input")

    @app.get("/raise-runtime-error")
    def raise_runtime_error() -> dict[str, str]:
        raise RuntimeError("service unavailable")

    @app.get("/raise-programming-undefined-table")
    def raise_programming_undefined_table() -> dict[str, str]:
        orig = SimpleNamespace(pgcode="42P01")
        raise ProgrammingError("SELECT 1", {}, orig)

    @app.get("/raise-programming-undefined-column")
    def raise_programming_undefined_column() -> dict[str, str]:
        orig = SimpleNamespace(pgcode="42703")
        raise ProgrammingError("INSERT INTO magic_links", {}, orig)

    @app.get("/raise-programming-undefined-column-message")
    def raise_programming_undefined_column_message() -> dict[str, str]:
        orig = Exception(
            'column "request_origin" of relation "magic_links" does not exist'
        )
        raise ProgrammingError("INSERT INTO magic_links", {}, orig)

    return app


def test_value_error_handler_returns_structured_response() -> None:
    app = _build_error_test_app()
    with TestClient(app) as client:
        response = client.get("/raise-value-error")

    assert response.status_code == 400
    assert response.json() == {
        "error_code": "BUSINESS_RULE_VIOLATION",
        "detail": "The operation violates a business rule",
    }


def test_runtime_error_handler_returns_structured_response() -> None:
    app = _build_error_test_app()
    with TestClient(app) as client:
        response = client.get("/raise-runtime-error")

    assert response.status_code == 503
    assert response.json() == {
        "error_code": "SERVICE_UNAVAILABLE",
        "detail": "The service is temporarily unavailable",
    }


def test_programming_error_undefined_table_maps_to_schema_outdated() -> None:
    app = _build_error_test_app()
    with TestClient(app) as client:
        response = client.get("/raise-programming-undefined-table")

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "schema_outdated"
    detail_lower = body["detail"].lower()
    assert "alembic" not in detail_lower
    assert "migration" not in detail_lower
    assert "administrator" in detail_lower or "try again" in detail_lower


def test_programming_error_undefined_column_maps_to_schema_outdated() -> None:
    app = _build_error_test_app()
    with TestClient(app) as client:
        response = client.get("/raise-programming-undefined-column")

    assert response.status_code == 503
    assert response.json()["error_code"] == "schema_outdated"


def test_programming_error_undefined_column_message_maps_to_schema_outdated() -> None:
    app = _build_error_test_app()
    with TestClient(app) as client:
        response = client.get("/raise-programming-undefined-column-message")

    assert response.status_code == 503
    assert response.json()["error_code"] == "schema_outdated"


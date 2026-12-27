"""Production CSRF must allow MCP JSON-RPC posts."""

from __future__ import annotations

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from api.security.config import load_security_config
from api.security.middleware import CSRFProtectionMiddleware


async def _ok(_request):  # noqa: ANN001
    return JSONResponse({"ok": True})


def _csrf_client() -> TestClient:
    app = Starlette(
        routes=[
            Route("/mcp", _ok, methods=["POST"]),
            Route("/admin/write", _ok, methods=["POST"]),
        ]
    )
    config = load_security_config("production")
    assert config.csrf.enabled is True
    return TestClient(CSRFProtectionMiddleware(app, config))


def test_mcp_post_skips_csrf_in_production() -> None:
    with _csrf_client() as client:
        response = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_unrelated_post_still_requires_csrf_in_production() -> None:
    with _csrf_client() as client:
        response = client.post("/admin/write", json={"ok": True})
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_token_missing"

"""Tomato gateway and eval-hook contract tests."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from api.bootstrap.app_factory import create_app
from api.bootstrap.dependencies import build_container
from api.config.settings import reset_settings_cache
from api.database import session as db_session
from api.tests.minimal_settings import PYTEST_ONLY_JWT_SECRET_KEY, sample_api_settings

pytestmark = pytest.mark.functional

_LOCAL_DB = "postgresql+asyncpg://fsdp_user:fsdp_password@localhost:5432/fsdp_platform"
_LOCAL_REDIS = "redis://127.0.0.1:6379/0"


@pytest.fixture
def tomato_api_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ENVIRONMENT", "test")
    monkeypatch.setenv("API_DATABASE_URL", os.getenv("API_DATABASE_URL") or _LOCAL_DB)
    monkeypatch.setenv("API_REDIS_URL", os.getenv("API_REDIS_URL") or _LOCAL_REDIS)
    monkeypatch.setenv("AUTH_JWT_SECRET_KEY", PYTEST_ONLY_JWT_SECRET_KEY)
    monkeypatch.setenv("MESSAGING_REDIS_URL", os.getenv("MESSAGING_REDIS_URL") or _LOCAL_REDIS)
    monkeypatch.setenv("MESSAGING_EVENT_BUS_DSN", os.getenv("MESSAGING_EVENT_BUS_DSN") or _LOCAL_REDIS)
    monkeypatch.setenv("TOMATO_USE_FAKE_PROVIDERS", "1")
    reset_settings_cache()
    db_session._engine = None
    db_session._session_factory = None
    yield
    reset_settings_cache()
    db_session._engine = None
    db_session._session_factory = None


def _client() -> TestClient:
    app = create_app(build_container(sample_api_settings()))
    return TestClient(app)


def test_eval_hooks_are_hidden_when_flag_is_off(
    tomato_api_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TOMATO_EVAL_HOOKS", raising=False)
    with _client() as client:
        response = client.get("/api/eval/providers")
    assert response.status_code == 404


def test_eval_providers_match_chaos_names(
    tomato_api_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOMATO_EVAL_HOOKS", "1")
    with _client() as client:
        response = client.get("/api/eval/providers")
    assert response.status_code == 200
    assert response.json() == {"providers": ["gemini", "groq"]}


def test_gateway_rejects_missing_api_key(tomato_api_env: None) -> None:
    with _client() as client:
        response = client.post(
            "/v1/chat/completions",
            json={"model": "auto", "messages": [{"role": "user", "content": "hello"}]},
        )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "missing_api_key"


def test_eval_team_key_can_complete_chat(
    tomato_api_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOMATO_EVAL_HOOKS", "1")
    monkeypatch.setenv("TOMATO_CHAOS_ENABLED", "1")
    with _client() as client:
        created = client.post("/api/eval/team", json={"rpm": 60, "budget_inr": 100})
        assert created.status_code == 200, created.text
        api_key = created.json()["api_key"]
        assert api_key.startswith("tom_")
        completion = client.post(
            "/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": "auto", "messages": [{"role": "user", "content": "hello"}]},
        )
        assert completion.status_code == 200, completion.text
        body = completion.json()
        assert body["object"] == "chat.completion"
        assert body["choices"][0]["message"]["role"] == "assistant"
        chaos = client.post(
            "/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "X-Tomato-Chaos": "fail-provider=groq",
            },
            json={"model": "auto", "messages": [{"role": "user", "content": "hello"}]},
        )
        assert chaos.status_code == 200, chaos.text
        stream = client.post(
            "/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "auto",
                "stream": True,
                "messages": [{"role": "user", "content": "hello"}],
            },
        )
        assert stream.status_code == 200, stream.text
        assert "text/event-stream" in stream.headers.get("content-type", "")
        assert "data: [DONE]" in stream.text
        tools = client.post(
            "/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "auto",
                "messages": [{"role": "user", "content": "refund ord_1001"}],
                "tools": [
                    {
                        "type": "function",
                        "function": {
                            "name": "get_order_details",
                            "parameters": {"type": "object", "properties": {}},
                        },
                    }
                ],
            },
        )
        assert tools.status_code == 200, tools.text
        assert tools.json()["choices"][0]["finish_reason"] == "tool_calls"
        models = client.get("/api/v1/tomato/models")
        assert models.status_code == 200, models.text
        payload = models.json()["models"]
        assert payload
        assert "quality_rank" in payload[0]
        assert "input_price_per_million" in payload[0]
        names = {row["model_name"] for row in payload}
        assert "gemini-3.5-flash-lite" in names
        assert "openai/gpt-oss-120b" in names
        assert "gemini-embedding-2" in names
        assert "gemini-2.0-flash" not in names
        assert "llama-3.3-70b-versatile" not in names
        embedding = next(row for row in payload if row["model_name"] == "gemini-embedding-2")
        assert embedding["is_embeddings_supported"] is True
        limits = client.get("/api/v1/tomato/provider-limits")
        assert limits.status_code == 200, limits.text
        limit_rows = limits.json()["provider_limits"]
        assert limit_rows
        lite = next(
            row
            for row in limit_rows
            if row["model_name"] == "gemini-3.5-flash-lite"
        )
        assert lite["requests_per_minute"] == 15
        assert lite["requests_per_day"] == 500
        assert lite["tokens_per_minute"] == 250000
        initialized = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test"}},
            },
        )
        assert initialized.status_code == 200, initialized.text
        assert initialized.json()["result"]["serverInfo"]["name"] == "tomato-ai-platform"
        listed = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in listed.json()["result"]["tools"]}
        assert {"top_spending_team", "spend_by_team", "gateway_health"} <= names
        called = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "top_spending_team", "arguments": {"date": "yesterday"}},
            },
        )
        assert called.status_code == 200, called.text
        payload = called.json()["result"]
        assert payload["isError"] is False
        assert "answer" in payload["structuredContent"]

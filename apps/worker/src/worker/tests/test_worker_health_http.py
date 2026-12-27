"""Worker HTTP health server used by Render free web-service probes."""

from __future__ import annotations

import json
import urllib.request
from logging import Logger

from worker.health.http_server import start_worker_health_server


class _NoopLogger(Logger):
    def __init__(self) -> None:
        super().__init__(name="test")


def test_worker_health_http_serves_probe() -> None:
    server = start_worker_health_server(
        service_name="background-jobs",
        environment="test",
        logger=_NoopLogger(),
        port=0,
    )
    assert server is not None
    try:
        port = server.server_address[1]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert response.status == 200
        assert payload["status"] == "healthy"
        assert payload["service"] == "background-jobs"
    finally:
        server.shutdown()
        server.server_close()

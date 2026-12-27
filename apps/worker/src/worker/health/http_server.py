"""HTTP health server so the worker can run as a Render free web service."""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging import Logger

from worker.health.status import build_health_snapshot

_HEALTH_PATHS = frozenset({"/", "/health", "/ready", "/ping"})


def resolve_health_port() -> int | None:
    """Return the probe port when the host injects PORT, else None for local runs."""
    raw = (os.getenv("PORT") or os.getenv("WORKER_HEALTH_PORT") or "").strip()
    if not raw:
        return None
    return int(raw)


def start_worker_health_server(
    *,
    service_name: str,
    environment: str,
    logger: Logger,
    port: int | None = None,
) -> ThreadingHTTPServer | None:
    """Bind ``/health`` on ``0.0.0.0`` when a probe port is configured."""
    bind_port = resolve_health_port() if port is None else port
    if bind_port is None:
        return None

    class WorkerHealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 — BaseHTTPRequestHandler API
            path = self.path.split("?", 1)[0]
            if path not in _HEALTH_PATHS:
                self.send_error(404, "Not found")
                return
            payload = build_health_snapshot(
                service_name=service_name,
                environment=environment,
            )
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            logger.debug("Worker health probe", extra={"detail": format % args})

    server = ThreadingHTTPServer(("0.0.0.0", bind_port), WorkerHealthHandler)
    thread = threading.Thread(
        target=server.serve_forever,
        name="worker-health-http",
        daemon=True,
    )
    thread.start()
    logger.info(
        "Worker health HTTP server started",
        extra={"event_type": "worker_health_http_started", "port": bind_port},
    )
    return server

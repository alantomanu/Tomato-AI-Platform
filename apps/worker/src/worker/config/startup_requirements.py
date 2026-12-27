"""Runtime requirements validated when the worker process starts (not in ``load_settings``)."""

from __future__ import annotations

import os

from py_config import ConfigError

from worker.config.settings import BackgroundJobsSettings
from worker.handlers.tomato_provider_adapters import (
    tomato_gemini_api_key,
    tomato_groq_api_key,
)


def validate_worker_serving_requirements(settings: BackgroundJobsSettings) -> None:
    """
    Ensure integrations required for the worker loop are configured before serving.

    Fails fast at process start instead of when a job handler first touches Redis or Postgres.
    """
    if settings.environment == "test":
        return

    if not (settings.database_url or "").strip():
        raise ConfigError(
            "WORKER_DATABASE_URL (or DATABASE_URL) is required for the background worker. "
            "See apps/worker/.env.example."
        )

    if not (settings.redis_url or "").strip():
        raise ConfigError(
            "WORKER_REDIS_URL (or REDIS_URL) is required for the background worker. "
            "See apps/worker/.env.example."
        )

    if settings.features.enable_email_notifications:
        try:
            settings.email.validate_smtp_settings()
            settings.email.validate_api_settings()
        except ValueError as exc:
            raise ConfigError(
                f"Email configuration is invalid or incomplete: {exc}. "
                "Fix the environment and restart the worker."
            ) from exc

    if (os.getenv("TOMATO_USE_FAKE_PROVIDERS") or "").lower() in {"1", "true", "yes"}:
        return

    missing: list[str] = []
    if not tomato_gemini_api_key():
        missing.append("GEMINI_API_KEY")
    if not tomato_groq_api_key():
        missing.append("GROQ_API_KEY")
    if missing:
        raise ConfigError(
            "Tomato worker provider keys are required at startup: "
            + ", ".join(missing)
            + ". Set them in apps/worker/.env (see apps/worker/.env.example)."
        )

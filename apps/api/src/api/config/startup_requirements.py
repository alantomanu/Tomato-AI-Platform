"""Runtime requirements validated when the API process starts (not in ``load_settings``).

Kept out of :func:`load_settings` so Alembic, one-off scripts, and tests that only need
``database_url`` are not forced to provide optional integration secrets.
"""

from __future__ import annotations

from py_config import ConfigError

from api.config.settings import BackendAPISettings


def validate_api_serving_requirements(settings: BackendAPISettings) -> None:
    """
    Ensure integrations required for operator-facing features are configured before serving traffic.

    Fails fast at process start instead of when an admin uses AI or auth-dependent flows.
    """
    if settings.environment == "test":
        return

    from infrastructure.config.settings import AIServiceSettings

    ai = AIServiceSettings()
    try:
        ai.validate_api_keys()
    except ValueError as exc:
        raise ConfigError(
            f"AI provider configuration is invalid or incomplete: {exc}. "
            "Fix the environment and restart the API (see apps/api/.env.example)."
        ) from exc

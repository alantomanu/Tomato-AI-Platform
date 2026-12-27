"""Map API service settings to application live-auth transaction config."""

from __future__ import annotations

from application.dto.live_auth_transaction_config import LiveAuthTransactionConfig

from api.config.settings import BackendAPISettings


def live_auth_transaction_config(settings: BackendAPISettings) -> LiveAuthTransactionConfig:
    return LiveAuthTransactionConfig(
        jwt_secret_key=settings.auth.jwt_secret_key,
        jwt_algorithm=settings.auth.jwt_algorithm,
        magic_link_base_url=settings.auth.magic_link_base_url,
        magic_link_expiry_minutes=settings.auth.magic_link_expiry_minutes,
        session_expiry_hours=settings.auth.session_expiry_hours,
        super_admin_public_name=settings.auth.super_admin_name,
        facial_embedding_match_threshold=settings.facial_embedding_match_threshold,
    )

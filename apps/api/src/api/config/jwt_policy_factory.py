"""Map API service settings to infrastructure JWT signing policy."""

from __future__ import annotations

from infrastructure.adapters.auth.jwt_handler import JwtAuthPolicy, JWTHandler

from api.config.settings import BackendAPISettings


def jwt_auth_policy_from_settings(settings: BackendAPISettings) -> JwtAuthPolicy:
    return JwtAuthPolicy(
        secret_key=settings.auth.jwt_secret_key,
        algorithm=settings.auth.jwt_algorithm,
        access_token_expire_minutes=settings.auth.jwt_access_token_expire_minutes,
        refresh_token_expire_days=settings.auth.jwt_refresh_token_expire_days,
    )


def jwt_handler_from_settings(settings: BackendAPISettings) -> JWTHandler:
    return JWTHandler(jwt_auth_policy_from_settings(settings))

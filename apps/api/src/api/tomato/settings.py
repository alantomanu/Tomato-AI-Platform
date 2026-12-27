"""Tomato gateway runtime flags loaded from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _flag(name: str, default: bool = False) -> bool:
    raw = (os.getenv(name) or "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class TomatoRuntimeSettings:
    api_key_pepper: str
    eval_hooks_enabled: bool
    chaos_enabled: bool
    admin_mutations_enabled: bool
    gemini_api_key: str
    groq_api_key: str
    gemini_model: str
    groq_model: str
    provider_timeout_seconds: float
    enqueue_timeout_seconds: float
    max_retries: int
    team_rpm: int
    key_rpm: int
    circuit_failure_threshold: int
    circuit_open_seconds: int
    cache_enabled: bool
    shadow_model: str
    embedding_timeout_seconds: float


def load_tomato_settings() -> TomatoRuntimeSettings:
    pepper = (os.getenv("TOMATO_API_KEY_PEPPER") or os.getenv("AUTH_JWT_SECRET_KEY") or "").strip()
    if len(pepper) < 16:
        pepper = "dev-tomato-pepper-change-me"
    environment = (os.getenv("API_ENVIRONMENT") or os.getenv("ENVIRONMENT") or "dev").lower()
    non_prod = environment in {"dev", "qa", "test", "development"}
    return TomatoRuntimeSettings(
        api_key_pepper=pepper,
        eval_hooks_enabled=_flag("TOMATO_EVAL_HOOKS"),
        chaos_enabled=_flag("TOMATO_CHAOS_ENABLED", default=non_prod),
        admin_mutations_enabled=_flag("TOMATO_ADMIN_MUTATIONS_ENABLED", default=non_prod),
        gemini_api_key=(os.getenv("GEMINI_API_KEY") or os.getenv("API_GEMINI_API_KEY") or "").strip(),
        groq_api_key=(os.getenv("GROQ_API_KEY") or "").strip(),
        gemini_model=(os.getenv("TOMATO_GEMINI_MODEL") or "gemini-3.5-flash").strip(),
        groq_model=(os.getenv("TOMATO_GROQ_MODEL") or "openai/gpt-oss-20b").strip(),
        provider_timeout_seconds=float(os.getenv("TOMATO_PROVIDER_TIMEOUT_SECONDS") or "30"),
        enqueue_timeout_seconds=float(os.getenv("TOMATO_ENQUEUE_TIMEOUT_SECONDS") or "0.2"),
        max_retries=int(os.getenv("TOMATO_PROVIDER_MAX_RETRIES") or "1"),
        team_rpm=int(os.getenv("TOMATO_DEFAULT_TEAM_RPM") or "60"),
        key_rpm=int(os.getenv("TOMATO_DEFAULT_KEY_RPM") or "60"),
        circuit_failure_threshold=int(os.getenv("TOMATO_CIRCUIT_FAILURE_THRESHOLD") or "5"),
        circuit_open_seconds=int(os.getenv("TOMATO_CIRCUIT_OPEN_SECONDS") or "30"),
        cache_enabled=_flag("TOMATO_CACHE_ENABLED", default=True),
        shadow_model=(os.getenv("TOMATO_SHADOW_MODEL") or "").strip(),
        embedding_timeout_seconds=float(os.getenv("TOMATO_EMBEDDING_TIMEOUT_SECONDS") or "8"),
    )

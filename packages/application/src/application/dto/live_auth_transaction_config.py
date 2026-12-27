"""Settings slice used by live auth transaction runners (no FastAPI / service imports)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LiveAuthTransactionConfig:
    """Scalar auth + face-login tuning passed into application runtime wiring."""

    jwt_secret_key: str
    jwt_algorithm: str
    magic_link_base_url: str
    magic_link_expiry_minutes: int
    session_expiry_hours: int
    super_admin_public_name: str | None
    facial_embedding_match_threshold: float

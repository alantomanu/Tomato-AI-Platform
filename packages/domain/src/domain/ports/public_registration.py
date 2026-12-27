"""Shared settings and commands for public invitation registration (HTTP + application use cases)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PublicRegistrationPortraitSettings:
    """Subset of API settings required by portrait storage and face-login bootstrap."""

    portrait_storage_enabled: bool
    portrait_storage_endpoint_url: str | None
    portrait_storage_access_key: str
    portrait_storage_secret_key: str
    portrait_storage_bucket: str
    portrait_storage_region: str
    portrait_storage_use_sse_s3: bool
    portrait_encryption_fernet_key: str


@dataclass(frozen=True)
class AcceptPublicRegistrationCommand:
    token: str
    name: str
    metadata: dict[str, str]

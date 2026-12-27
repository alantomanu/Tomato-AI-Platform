"""Sync ``API_INITIAL_APPLICATION_*`` from env into ``api_applications`` at startup."""

from __future__ import annotations

import logging
import uuid

from infrastructure.database.models import ApiApplication
from infrastructure.database.tenant_ids import DEFAULT_TENANT_ID
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.config.settings import BackendAPISettings
from api.security.api_client_secret import hash_client_secret

logger = logging.getLogger(__name__)

# Scopes for the env-configured bootstrap client: machine token + ability to register more apps.
INITIAL_APPLICATION_SCOPES: list[str] = ["api:read", "api:applications:register"]

_MAX_CLIENT_ID_LEN = 64


async def ensure_initial_api_application(db: AsyncSession, settings: BackendAPISettings) -> None:
    """
    When ``API_INITIAL_APPLICATION_CLIENT_ID`` and ``API_INITIAL_APPLICATION_CLIENT_SECRET``
    are set, upsert a matching ``api_applications`` row (hash rotation when secret changes).

    Use the same id/secret in admin-web ``ADMIN_WEB_FSDP_CLIENT_*`` so the BFF can obtain JWTs.
    """
    client_id = (settings.initial_application_client_id or "").strip()
    secret = (settings.initial_application_client_secret or "").strip()
    if not client_id and not secret:
        return
    if not client_id or not secret:
        logger.warning(
            "API_INITIAL_APPLICATION_CLIENT_ID and API_INITIAL_APPLICATION_CLIENT_SECRET "
            "must both be set; skipping initial application bootstrap.",
        )
        return
    if len(client_id) > _MAX_CLIENT_ID_LEN:
        raise ValueError(
            f"API_INITIAL_APPLICATION_CLIENT_ID must be at most {_MAX_CLIENT_ID_LEN} characters "
            "(matches api_applications.client_id).",
        )

    display_name = (settings.initial_application_display_name or "Bootstrap application").strip()
    salt, secret_hash = hash_client_secret(secret)

    result = await db.execute(select(ApiApplication).where(ApiApplication.client_id == client_id))
    row = result.scalar_one_or_none()
    if row is not None:
        row.client_secret_salt = salt
        row.client_secret_hash = secret_hash
        row.allowed_scopes = list(INITIAL_APPLICATION_SCOPES)
        row.display_name = display_name or row.display_name
        row.status = "active"
        logger.info(
            "Updated initial application from env (client_id present).",
            extra={"client_id": client_id},
        )
        return

    row = ApiApplication(
        id=uuid.uuid4(),
        tenant_id=DEFAULT_TENANT_ID,
        display_name=display_name or "Bootstrap application",
        client_id=client_id,
        client_secret_salt=salt,
        client_secret_hash=secret_hash,
        allowed_scopes=list(INITIAL_APPLICATION_SCOPES),
        status="active",
    )
    db.add(row)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        logger.warning(
            "Initial application insert hit IntegrityError (concurrent startup); applying update.",
            extra={"client_id": client_id},
        )
        result2 = await db.execute(select(ApiApplication).where(ApiApplication.client_id == client_id))
        existing = result2.scalar_one_or_none()
        if existing is None:
            logger.exception("Initial application missing after IntegrityError.")
            raise RuntimeError(
                "Failed to upsert initial application after IntegrityError.",
            ) from None
        existing.client_secret_salt = salt
        existing.client_secret_hash = secret_hash
        existing.allowed_scopes = list(INITIAL_APPLICATION_SCOPES)
        existing.display_name = display_name or existing.display_name
        existing.status = "active"
        logger.info(
            "Updated initial application after concurrent insert.",
            extra={"client_id": client_id},
        )
        return

    logger.info(
        "Registered initial application from env.",
        extra={"client_id": client_id},
    )

"""First-deploy bootstrap: create super admin from env when the user table is empty."""

from __future__ import annotations

import logging

from infrastructure.adapters.database.platform_user_repository import PlatformUserRepository
from infrastructure.database.models import PlatformUser
from infrastructure.database.platform_roles import replace_user_platform_roles
from infrastructure.database.tenant_ids import DEFAULT_TENANT_ID
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.config.settings import BackendAPISettings

logger = logging.getLogger(__name__)


async def bootstrap_super_admin_if_empty(
    db: AsyncSession,
    super_admin_email: str,
    super_admin_name: str,
) -> None:
    """
    When there are zero platform users, create the initial super admin from env.

    After any user exists, this is a no-op (roles are managed only in the database).
    """
    total = int(await db.scalar(select(func.count()).select_from(PlatformUser)) or 0)
    if total > 0:
        logger.info("User table is not empty; skipping env-based super-admin bootstrap.")
        return

    email_norm = super_admin_email.strip().lower()
    display = (super_admin_name or "Super Admin").strip() or "Super Admin"
    platform_user_repo = PlatformUserRepository(db)

    try:
        row = await platform_user_repo.create(
            email=email_norm,
            name=display,
            tenant_id=DEFAULT_TENANT_ID,
        )
        await replace_user_platform_roles(db, row.id, ["super_admin"])
        logger.info(
            "Initial super admin created from AUTH_SUPER_ADMIN_* (empty database).",
            extra={"email": email_norm},
        )
    except IntegrityError:
        await db.rollback()
        logger.warning(
            "Super-admin bootstrap hit a uniqueness conflict (likely concurrent startup); "
            "assuming another instance created the first user.",
        )


async def run_bootstrap(db: AsyncSession, settings: BackendAPISettings) -> None:
    """Run first-deploy bootstrap when enabled and ``AUTH_SUPER_ADMIN_EMAIL`` is set."""
    if not settings.auth.enable_super_admin_bootstrap:
        logger.info("Super admin bootstrap disabled (AUTH_ENABLE_SUPER_ADMIN_BOOTSTRAP=false).")
        return

    if not settings.auth.super_admin_email:
        logger.warning(
            "AUTH_SUPER_ADMIN_EMAIL is not set; cannot seed the first super admin on an empty database.",
        )
        return

    name = settings.auth.super_admin_name or "Super Admin"
    await bootstrap_super_admin_if_empty(
        db,
        super_admin_email=settings.auth.super_admin_email,
        super_admin_name=name,
    )

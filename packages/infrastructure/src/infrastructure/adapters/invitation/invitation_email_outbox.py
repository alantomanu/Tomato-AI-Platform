"""Enqueue invitation notification emails via the transactional outbox."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Protocol

from domain.events.auth import MagicLinkRequested
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.database.auth_clean_repositories import AuthOutboxSqlRepository


class InvitationEmailAuthConfig(Protocol):
    """Structural subset of auth settings (avoids application ↔ infrastructure import cycle)."""

    invitation_accept_base_url: str | None
    admin_invitation_accept_base_url: str | None

_INVITE_ADMIN_PORTAL_ROLES = frozenset({"admin", "super_admin"})


def _accept_invitation_url(base_url: str, raw_token: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    if not base:
        base = "http://localhost:3001/auth/accept-invitation"
    return f"{base}?token={raw_token}"


def resolve_invitation_accept_base_url(
    auth: InvitationEmailAuthConfig,
    invitation_roles: Iterable[str],
) -> str:
    """PlatformUser-only invites use client-web; any admin/super_admin role uses admin-web."""
    keys = {
        str(r).strip().lower()
        for r in invitation_roles
        if r is not None and str(r).strip()
    }
    if keys & _INVITE_ADMIN_PORTAL_ROLES:
        admin_base = (auth.admin_invitation_accept_base_url or "").strip().rstrip("/")
        if admin_base:
            return admin_base
    user_base = (auth.invitation_accept_base_url or "").strip().rstrip("/")
    return user_base or "http://localhost:3001/auth/accept-invitation"


async def enqueue_invitation_email_job(
    db: AsyncSession,
    auth: InvitationEmailAuthConfig,
    *,
    recipient_email: str,
    raw_token: str,
    expires_at: datetime,
    invitation_roles: list[str],
) -> None:
    """
    Write ``auth.magic_link_requested`` to the outbox so the worker sends email.

    Reuses the magic-link email template and handler; the acceptance URL is chosen
    from invite roles (admin-web vs client-web).
    """
    now = datetime.utcnow()
    delta = expires_at - now
    expires_in_minutes = max(1, int(delta.total_seconds() / 60))

    accept_base = resolve_invitation_accept_base_url(auth, invitation_roles)
    invitation_url = _accept_invitation_url(accept_base, raw_token)
    event = MagicLinkRequested.create(
        email=recipient_email,
        magic_link_url=invitation_url,
        expires_in_minutes=expires_in_minutes,
        user_id=None,
    )
    outbox = AuthOutboxSqlRepository(db)
    await outbox.save(event)

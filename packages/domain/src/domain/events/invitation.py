"""Domain events for invitation lifecycle."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from domain.events.base import DomainEvent


@dataclass(frozen=True)
class InvitationCreated(DomainEvent):
    """Event emitted when an invitation is created."""

    @staticmethod
    def create(
        *,
        invitation_id: str,
        email: str,
        role: str,
        invited_by: str,
        expires_at: datetime,
        metadata: dict[str, str] | None = None,
        timestamp: datetime | None = None,
    ) -> InvitationCreated:
        ts = timestamp or DomainEvent.now()
        return InvitationCreated(
            event_id=DomainEvent.generate_event_id(),
            event_type="invitation.created",
            timestamp=ts,
            aggregate_id=invitation_id,
            payload={
                "invitation_id": invitation_id,
                "email": email,
                "role": role,
                "invited_by": invited_by,
                "expires_at": expires_at.isoformat(),
                "metadata": metadata or {},
            },
        )


@dataclass(frozen=True)
class InvitationSent(DomainEvent):
    """Event emitted when an invitation email is sent."""

    @staticmethod
    def create(
        *,
        invitation_id: str,
        email: str,
        role: str,
        sent_at: datetime,
        timestamp: datetime | None = None,
    ) -> InvitationSent:
        ts = timestamp or DomainEvent.now()
        return InvitationSent(
            event_id=DomainEvent.generate_event_id(),
            event_type="invitation.sent",
            timestamp=ts,
            aggregate_id=invitation_id,
            payload={
                "invitation_id": invitation_id,
                "email": email,
                "role": role,
                "sent_at": sent_at.isoformat(),
            },
        )


@dataclass(frozen=True)
class InvitationAccepted(DomainEvent):
    """Event emitted when an invitation is accepted."""

    @staticmethod
    def create(
        *,
        invitation_id: str,
        email: str,
        role: str,
        accepted_by_user_id: str,
        accepted_at: datetime,
        timestamp: datetime | None = None,
    ) -> InvitationAccepted:
        ts = timestamp or DomainEvent.now()
        return InvitationAccepted(
            event_id=DomainEvent.generate_event_id(),
            event_type="invitation.accepted",
            timestamp=ts,
            aggregate_id=invitation_id,
            payload={
                "invitation_id": invitation_id,
                "email": email,
                "role": role,
                "accepted_by_user_id": accepted_by_user_id,
                "accepted_at": accepted_at.isoformat(),
            },
        )


@dataclass(frozen=True)
class InvitationRevoked(DomainEvent):
    """Event emitted when an invitation is revoked."""

    @staticmethod
    def create(
        *,
        invitation_id: str,
        email: str,
        revoked_by: str,
        revoked_at: datetime,
        reason: str | None = None,
        timestamp: datetime | None = None,
    ) -> InvitationRevoked:
        ts = timestamp or DomainEvent.now()
        payload: dict[str, Any] = {
            "invitation_id": invitation_id,
            "email": email,
            "revoked_by": revoked_by,
            "revoked_at": revoked_at.isoformat(),
        }
        if reason is not None:
            payload["reason"] = reason
        return InvitationRevoked(
            event_id=DomainEvent.generate_event_id(),
            event_type="invitation.revoked",
            timestamp=ts,
            aggregate_id=invitation_id,
            payload=payload,
        )


@dataclass(frozen=True)
class InvitationExpired(DomainEvent):
    """Event emitted when an invitation expires."""

    @staticmethod
    def create(
        *,
        invitation_id: str,
        email: str,
        expired_at: datetime,
        timestamp: datetime | None = None,
    ) -> InvitationExpired:
        ts = timestamp or DomainEvent.now()
        return InvitationExpired(
            event_id=DomainEvent.generate_event_id(),
            event_type="invitation.expired",
            timestamp=ts,
            aggregate_id=invitation_id,
            payload={
                "invitation_id": invitation_id,
                "email": email,
                "expired_at": expired_at.isoformat(),
            },
        )

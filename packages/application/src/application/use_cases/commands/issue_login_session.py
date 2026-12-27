"""Create an authenticated session for a platform_user member (shared login completion path)."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from domain.entities.auth import AuthSession, DeviceContext, SessionId, UserRole
from domain.entities.platform_user import PlatformUser
from domain.events.auth import SessionCreated
from domain.platform_roles import normalize_stored_platform_roles
from domain.repositories.auth_repository import SessionRepository as AuthSessionRepository
from domain.repositories.platform_user_repository import PlatformUserRepository
from eventing.interfaces import OutboxRepository
from eventing.types import EventEnvelope, EventMetadata
from observability.correlation import CorrelationContext

from application.dto.auth_dto import DeviceContextDTO, LoginResponseDTO, SessionDTO
from application.ports.jwt_access_token import JwtAccessTokenIssuer
from application.services.device_context_service import DeviceContextService
from application.services.session_display_name import (
    effective_portal_role,
    resolve_session_display_name,
)
from application.services.token_service import TokenService


def wrap_auth_event_for_outbox(domain_event) -> EventEnvelope:
    """Wrap a domain auth event for the transactional outbox."""
    context = CorrelationContext.current()
    metadata = EventMetadata(
        correlation_id=context.correlation_id
        or domain_event.payload.get("correlation_id", domain_event.event_id),
        causation_id=context.causation_id,
        timestamp=domain_event.timestamp,
        user_id=domain_event.payload.get("user_id"),
        source=domain_event.payload.get("source", "backend-api"),
    )
    return EventEnvelope(
        event_id=domain_event.event_id,
        event_type=domain_event.event_type,
        aggregate_id=domain_event.aggregate_id,
        payload=domain_event.payload,
        metadata=metadata,
    )


class IssueLoginSessionUseCase:
    """Persist session, emit SessionCreated, and return ``LoginResponseDTO``.

    Enforces a single active browser session per account: a new login revokes
    any prior active sessions for the same member so the previous device is signed out.
    """

    def __init__(
        self,
        session_repository: AuthSessionRepository,
        platform_user_repository: PlatformUserRepository,
        token_service: TokenService,
        device_context_service: DeviceContextService,
        jwt_access_token_issuer: JwtAccessTokenIssuer,
        outbox_repository: OutboxRepository | None = None,
        session_expiry_hours: int = 24,
        super_admin_public_name: str | None = None,
    ) -> None:
        self._session_repo = session_repository
        self._platform_user_repo = platform_user_repository
        self._token_service = token_service
        self._jwt_access_token_issuer = jwt_access_token_issuer
        self._device_context_service = device_context_service
        self._outbox_repo = outbox_repository
        self._session_expiry_hours = session_expiry_hours
        self._super_admin_public_name = (
            super_admin_public_name.strip() if super_admin_public_name else None
        )

    async def execute(
        self,
        platform_user: PlatformUser,
        device_context: DeviceContextDTO | None = None,
    ) -> LoginResponseDTO:
        now = datetime.utcnow()
        stored_roles = await self._platform_user_repo.assigned_roles_for(platform_user.id)
        portal = effective_portal_role(None, stored_roles)
        user_role = (
            UserRole.ADMIN if portal in ("super_admin", "admin") else UserRole.MEMBER
        )

        _refresh_token, refresh_token_hash = self._token_service.generate_refresh_token()

        extracted_device_context = None
        if device_context:
            device_context_data = self._device_context_service.extract_from_request(
                user_agent=device_context.user_agent,
                ip_address=device_context.ip_address,
                headers=device_context.headers,
            )
            extracted_device_context = DeviceContext(
                session_binding_id=device_context_data.session_binding_id,
                normalized_user_agent=device_context_data.normalized_user_agent,
                platform=device_context_data.platform,
                client_hints=device_context_data.client_hints,
                risk_score=device_context_data.risk_score,
                metadata=device_context_data.metadata,
            )

        await self._session_repo.revoke_all_for_user(platform_user.id, now)

        session_id = SessionId(value=secrets.token_urlsafe(32))
        expires_at = now + timedelta(hours=self._session_expiry_hours)

        session = AuthSession(
            id=session_id,
            user_id=platform_user.id,
            role=user_role,
            created_at=now,
            expires_at=expires_at,
            refresh_token_hash=refresh_token_hash,
            device_context=extracted_device_context,
            last_activity=now,
        )

        await self._session_repo.save(session)
        await self._platform_user_repo.update_last_login(platform_user.id)

        merged_roles = normalize_stored_platform_roles(stored_roles)
        display_name = resolve_session_display_name(
            platform_user.name,
            merged_roles,
            self._super_admin_public_name,
        )
        portal_role = effective_portal_role(session.role.value, stored_roles)

        if self._outbox_repo:
            device_ctx_dict = None
            if extracted_device_context:
                device_ctx_dict = {
                    "binding_id": extracted_device_context.session_binding_id,
                    "user_agent": extracted_device_context.normalized_user_agent,
                    "platform": extracted_device_context.platform,
                    "risk_score": extracted_device_context.risk_score,
                }

            event = SessionCreated.create(
                session_id=session.id.value,
                user_id=str(platform_user.id.value),
                role=portal_role,
                device_context=device_ctx_dict,
                ip_address=device_context.ip_address if device_context else None,
            )
            await self._outbox_repo.save(wrap_auth_event_for_outbox(event))

        session_dto = SessionDTO(
            session_id=session.id.value,
            user_id=str(platform_user.id.value),
            email=platform_user.email,
            role=portal_role,
            display_name=display_name,
            created_at=session.created_at,
            expires_at=session.expires_at,
            is_active=True,
        )

        access_token = self._jwt_access_token_issuer.generate_jwt(
            user_id=str(platform_user.id.value),
            role=portal_role,
            session_id=session.id.value,
            expires_in_seconds=900,
        )

        return LoginResponseDTO(
            session=session_dto,
            message="Login successful",
            access_token=access_token,
        )

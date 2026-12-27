"""Use case for verifying a magic link and creating a session."""

from datetime import datetime

from domain.errors.auth_errors import (
    ExpiredTokenError,
    InvalidTokenError,
    TokenAlreadyUsedError,
)
from domain.events.auth import AuthenticationFailed
from domain.repositories.auth_repository import (
    MagicLinkRepository,
)
from domain.repositories.auth_repository import (
    SessionRepository as AuthSessionRepository,
)
from domain.repositories.platform_user_repository import PlatformUserRepository
from eventing.interfaces import OutboxRepository
from shared.http.public_origin import (
    normalize_public_browser_origin,
    origin_from_magic_link_page_url,
)

from application.dto.auth_dto import DeviceContextDTO, LoginResponseDTO, MagicLinkVerifyDTO
from application.interfaces.auth_gateways import PasswordHashingService
from application.ports.jwt_access_token import JwtAccessTokenIssuer
from application.services.device_context_service import DeviceContextService
from application.services.token_service import TokenService
from application.use_cases.commands.issue_login_session import (
    IssueLoginSessionUseCase,
    wrap_auth_event_for_outbox,
)


def _magic_link_fingerprint_has_binding(stored: dict | None) -> bool:
    """True when a persisted snapshot contains at least one comparable signal."""
    if not stored:
        return False
    for value in stored.values():
        if value is None:
            continue
        if str(value).strip():
            return True
    return False


class VerifyMagicLinkUseCase:
    """
    Use case for verifying a magic link and creating an authentication session.

    Business rules:
    - Token must be valid (not expired, not used)
    - Token is single-use
    - Create new session after successful verification (other active sessions for
      the same account are revoked first so only the latest login stays valid)
    - Session expires after configured duration
    - Generate refresh token for token rotation
    - Capture device/session context for binding
    - Mark token as used
    """

    def __init__(
        self,
        magic_link_repository: MagicLinkRepository,
        session_repository: AuthSessionRepository,
        platform_user_repository: PlatformUserRepository,
        hashing_service: PasswordHashingService,
        token_service: TokenService,
        jwt_access_token_issuer: JwtAccessTokenIssuer,
        device_context_service: DeviceContextService,
        outbox_repository: OutboxRepository | None = None,
        session_expiry_hours: int = 24,
        super_admin_public_name: str | None = None,
        magic_link_base_url: str = "",
    ) -> None:
        """
        Initialize use case with dependencies.

        Args:
            magic_link_repository: Repository for magic links
            session_repository: Repository for sessions
            platform_user_repository: Repository for platform_user entities
            hashing_service: Password hashing service
            token_service: Token generation service
            device_context_service: Device context extraction service
            outbox_repository: Outbox repository for event publishing
            session_expiry_hours: Session validity duration
        """
        self._magic_link_repo = magic_link_repository
        self._platform_user_repo = platform_user_repository
        self._hashing_service = hashing_service
        self._device_context_service = device_context_service
        self._outbox_repo = outbox_repository
        self._magic_link_base_url = (magic_link_base_url or "").strip()
        self._session_expiry_hours = session_expiry_hours
        self._super_admin_public_name = (
            super_admin_public_name.strip() if super_admin_public_name else None
        )
        self._issue_login_session = IssueLoginSessionUseCase(
            session_repository=session_repository,
            platform_user_repository=platform_user_repository,
            token_service=token_service,
            device_context_service=device_context_service,
            jwt_access_token_issuer=jwt_access_token_issuer,
            outbox_repository=outbox_repository,
            session_expiry_hours=session_expiry_hours,
            super_admin_public_name=super_admin_public_name,
        )

    async def execute(
        self,
        request: MagicLinkVerifyDTO,
        device_context: DeviceContextDTO | None = None,
    ) -> LoginResponseDTO:
        """
        Execute the magic link verification use case.

        Args:
            request: Magic link verification DTO

        Returns:
            Login response DTO with session information

        Raises:
            InvalidTokenError: If token is invalid
            ExpiredTokenError: If token has expired
            TokenAlreadyUsedError: If token has been used
        """
        token = request.token.strip()
        token_hash = self._hashing_service.hash(token)

        # Find magic link by token hash
        magic_link = await self._magic_link_repo.find_by_token_hash(token_hash)

        if not magic_link:
            # Emit failed authentication event
            if self._outbox_repo:
                event = AuthenticationFailed.create(
                    email=None,
                    failure_reason="Invalid or expired magic link",
                    failure_type="invalid_magic_link",
                    ip_address=device_context.ip_address if device_context else None,
                    user_agent=device_context.user_agent if device_context else None,
                )
                await self._outbox_repo.save(wrap_auth_event_for_outbox(event))

            raise InvalidTokenError("Invalid or expired magic link")

        now = datetime.utcnow()

        # Validate token
        if magic_link.used:
            # Emit reuse attempt event
            if self._outbox_repo:
                event = AuthenticationFailed.create(
                    email=magic_link.email,
                    failure_reason="Magic link already used",
                    failure_type="magic_link_reused",
                    ip_address=device_context.ip_address if device_context else None,
                    user_agent=device_context.user_agent if device_context else None,
                )
                await self._outbox_repo.save(wrap_auth_event_for_outbox(event))

            raise TokenAlreadyUsedError()

        if magic_link.is_expired(now):
            # Emit expired token event
            if self._outbox_repo:
                event = AuthenticationFailed.create(
                    email=magic_link.email,
                    failure_reason="Magic link expired",
                    failure_type="magic_link_expired",
                    ip_address=device_context.ip_address if device_context else None,
                    user_agent=device_context.user_agent if device_context else None,
                )
                await self._outbox_repo.save(wrap_auth_event_for_outbox(event))

            raise ExpiredTokenError()

        if not magic_link.is_valid(now):
            raise InvalidTokenError("Magic link is no longer valid")

        if magic_link.request_origin:
            actual = normalize_public_browser_origin(
                request.client_origin
            ) or origin_from_magic_link_page_url(self._magic_link_base_url)
            if not actual or actual != magic_link.request_origin:
                if self._outbox_repo:
                    event = AuthenticationFailed.create(
                        email=magic_link.email,
                        failure_reason="Magic link client origin mismatch",
                        failure_type="magic_link_origin_mismatch",
                        ip_address=device_context.ip_address if device_context else None,
                        user_agent=device_context.user_agent if device_context else None,
                    )
                    await self._outbox_repo.save(wrap_auth_event_for_outbox(event))
                raise InvalidTokenError("Invalid or expired magic link")

        if _magic_link_fingerprint_has_binding(magic_link.request_device_fingerprint):
            if not device_context:
                if self._outbox_repo:
                    event = AuthenticationFailed.create(
                        email=magic_link.email,
                        failure_reason="Magic link device context missing at verify",
                        failure_type="magic_link_device_mismatch",
                        ip_address=None,
                        user_agent=None,
                    )
                    await self._outbox_repo.save(wrap_auth_event_for_outbox(event))
                raise InvalidTokenError("Invalid or expired magic link")
            current_fp = self._device_context_service.build_login_environment_fingerprint(
                user_agent=device_context.user_agent,
                ip_address=device_context.ip_address,
                headers=dict(device_context.headers) if device_context.headers else {},
            )
            if not self._device_context_service.magic_link_fingerprints_match(
                magic_link.request_device_fingerprint or {},
                current_fp,
            ):
                if self._outbox_repo:
                    event = AuthenticationFailed.create(
                        email=magic_link.email,
                        failure_reason="Magic link client environment mismatch",
                        failure_type="magic_link_device_mismatch",
                        ip_address=device_context.ip_address,
                        user_agent=device_context.user_agent,
                    )
                    await self._outbox_repo.save(wrap_auth_event_for_outbox(event))
                raise InvalidTokenError("Invalid or expired magic link")

        # Mark token as used
        magic_link.mark_as_used(now)
        await self._magic_link_repo.save(magic_link)

        platform_user = await self._platform_user_repo.find_or_create_by_email(magic_link.email)
        return await self._issue_login_session.execute(platform_user, device_context)

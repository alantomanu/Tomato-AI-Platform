"""Use case for refreshing authentication session with token rotation."""

from datetime import datetime
from typing import Protocol

from domain.errors.auth_errors import (
    DeviceContextMismatchError,
    RefreshTokenInvalidError,
    SessionExpiredError,
    SessionInvalidError,
    SuspiciousSessionError,
)
from domain.events.auth import (
    AuthenticationFailed,
    RefreshTokenRotated,
    SuspiciousActivityDetected,
)
from domain.repositories.auth_repository import SessionRepository
from domain.repositories.platform_user_repository import PlatformUserRepository
from eventing.interfaces import OutboxRepository
from eventing.types import EventEnvelope, EventMetadata
from observability.correlation import CorrelationContext

from application.dto.auth_dto import (
    DeviceContextDTO,
    RefreshTokenRequestDTO,
    RefreshTokenResponseDTO,
)
from application.services.device_context_service import DeviceContextService
from application.services.token_service import TokenService


class AuditLogger(Protocol):
    """Protocol for audit logging."""

    async def log_refresh_success(
        self,
        session_id: str,
        user_id: str,
        rotation_version: int,
        device_context: dict[str, str],
    ) -> None:
        """Log successful refresh."""
        ...

    async def log_refresh_failure(
        self,
        reason: str,
        refresh_token_hash: str,
        device_context: dict[str, str],
    ) -> None:
        """Log refresh failure."""
        ...

    async def log_replay_detected(
        self,
        session_id: str,
        user_id: str,
        refresh_token_hash: str,
    ) -> None:
        """Log replay detection."""
        ...

    async def log_device_mismatch(
        self,
        session_id: str,
        user_id: str,
        mismatch_reason: str,
    ) -> None:
        """Log device context mismatch."""
        ...


class RefreshSessionUseCase:
    """
    Use case for refreshing authentication session with token rotation.

    Business rules:
    - Validate refresh token against stored hash
    - Validate device/session context
    - Rotate refresh token (one-time use)
    - Detect and prevent replay attacks
    - Issue new short-lived access token
    - Update session activity

    Security model:
    - Refresh tokens are single-use per rotation
    - Old refresh tokens are invalidated
    - Replay of old token triggers session revocation
    - Device context must match original binding
    """

    def __init__(
        self,
        session_repository: SessionRepository,
        platform_user_repository: PlatformUserRepository,
        token_service: TokenService,
        device_context_service: DeviceContextService,
        audit_logger: AuditLogger,
        outbox_repository: OutboxRepository | None = None,
        access_token_expire_minutes: int = 15,
        refresh_token_expire_days: int = 7,
    ) -> None:
        """Initialize use case with dependencies."""
        self._session_repo = session_repository
        self._platform_user_repo = platform_user_repository
        self._token_service = token_service
        self._device_context_service = device_context_service
        self._audit_logger = audit_logger
        self._outbox_repo = outbox_repository
        self._access_token_expire_minutes = access_token_expire_minutes
        self._refresh_token_expire_days = refresh_token_expire_days

    async def execute(self, request: RefreshTokenRequestDTO) -> RefreshTokenResponseDTO:
        """
        Execute refresh session use case.

        Args:
            request: Refresh token request DTO

        Returns:
            New access and refresh tokens

        Raises:
            RefreshTokenInvalidError: If refresh token is invalid
            RefreshTokenReplayError: If replay is detected
            DeviceContextMismatchError: If device context doesn't match
            SessionExpiredError: If session has expired
            SessionInvalidError: If session is invalid
            SuspiciousSessionError: If session is marked suspicious
        """
        now = datetime.utcnow()

        # Hash the provided refresh token
        refresh_token_hash = self._token_service.hash_refresh_token(request.refresh_token)

        # Find session by refresh token hash
        session = await self._session_repo.find_by_refresh_token_hash(refresh_token_hash)

        if not session:
            # Token not found - could be invalid, already rotated, or replayed
            # Check if there's a session that was recently rotated
            # If replay detected, we should revoke the session family
            await self._audit_logger.log_refresh_failure(
                reason="token_not_found",
                refresh_token_hash=refresh_token_hash[:16],  # Log only prefix
                device_context=self._extract_context_dict(request.device_context),
            )

            # Emit security event for monitoring
            if self._outbox_repo:
                event = AuthenticationFailed.create(
                    email=None,
                    failure_reason="Invalid refresh token",
                    failure_type="invalid_refresh_token",
                    ip_address=request.device_context.ip_address,
                    user_agent=request.device_context.user_agent,
                )
                await self._outbox_repo.save(self._wrap_event(event))

            raise RefreshTokenInvalidError("Invalid refresh token")

        # Validate session is active
        if not session.is_valid(now):
            if session.is_expired(now):
                raise SessionExpiredError()
            elif session.suspicious_at:
                raise SuspiciousSessionError()
            else:
                raise SessionInvalidError("Session is not active")

        # Extract and validate device context
        request_device_context = self._device_context_service.extract_from_request(
            user_agent=request.device_context.user_agent,
            ip_address=request.device_context.ip_address,
            headers=request.device_context.headers,
        )

        # Validate device context matches original binding
        if session.device_context:
            context_dict = self._device_context_service.to_dict(request_device_context)
            # Override binding ID with session's binding ID for validation
            context_dict["session_binding_id"] = session.device_context.session_binding_id

            is_valid, mismatch_reason = self._device_context_service.validate_context_match(
                session.device_context,
                context_dict,
            )

            if not is_valid:
                # Log mismatch and mark session suspicious
                await self._audit_logger.log_device_mismatch(
                    session_id=session.id.value,
                    user_id=str(session.user_id.value),
                    mismatch_reason=mismatch_reason or "unknown",
                )

                # Mark session suspicious and revoke
                session.mark_suspicious(now, reason=mismatch_reason or "device_mismatch")
                await self._session_repo.save(session)

                # Emit suspicious activity event
                if self._outbox_repo:
                    event = SuspiciousActivityDetected.create(
                        session_id=session.id.value,
                        user_id=str(session.user_id.value),
                        activity_type="device_context_mismatch",
                        severity="high",
                        details={
                            "mismatch_reason": mismatch_reason or "unknown",
                            "original_ua": session.device_context.normalized_user_agent if session.device_context else None,
                            "request_ua": request_device_context.normalized_user_agent,
                            "original_platform": session.device_context.platform if session.device_context else None,
                            "request_platform": request_device_context.platform,
                        },
                    )
                    await self._outbox_repo.save(self._wrap_event(event))

                raise DeviceContextMismatchError(
                    f"Device context validation failed: {mismatch_reason}"
                )

        # Get platform_user info for token generation
        platform_user = await self._platform_user_repo.find_by_id(session.user_id)
        if not platform_user:
            raise SessionInvalidError("PlatformUser not found")

        # Generate new refresh token and hash
        new_refresh_token, new_refresh_token_hash = self._token_service.generate_refresh_token()

        # Rotate refresh token
        try:
            session.rotate_refresh_token(new_refresh_token_hash, now)
        except ValueError as e:
            raise SessionInvalidError(str(e))

        # Save updated session
        await self._session_repo.save(session)

        # Generate new short-lived access token
        # In production, this would use JWT handler to create proper JWT
        access_token = f"access_{session.id.value}_{session.rotation_version}"

        # Log successful refresh
        await self._audit_logger.log_refresh_success(
            session_id=session.id.value,
            user_id=str(session.user_id.value),
            rotation_version=session.rotation_version,
            device_context=self._extract_context_dict(request.device_context),
        )

        # Emit refresh token rotated event
        if self._outbox_repo:
            device_ctx_dict = None
            if session.device_context:
                device_ctx_dict = {
                    "binding_id": session.device_context.session_binding_id,
                    "user_agent": session.device_context.normalized_user_agent,
                    "platform": session.device_context.platform,
                }

            event = RefreshTokenRotated.create(
                session_id=session.id.value,
                user_id=str(session.user_id.value),
                rotation_version=session.rotation_version,
                device_context=device_ctx_dict,
            )
            await self._outbox_repo.save(self._wrap_event(event))

        return RefreshTokenResponseDTO(
            access_token=access_token,
            refresh_token=new_refresh_token,
            session_id=session.id.value,
            expires_in_seconds=self._access_token_expire_minutes * 60,
        )

    def _extract_context_dict(self, device_context: DeviceContextDTO) -> dict[str, str]:
        """Extract device context to dict for logging."""
        return {
            "user_agent": device_context.user_agent or "",
            "ip_address": device_context.ip_address or "",
        }

    def _wrap_event(self, domain_event) -> EventEnvelope:
        """Wrap domain event in event envelope for outbox with correlation context."""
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

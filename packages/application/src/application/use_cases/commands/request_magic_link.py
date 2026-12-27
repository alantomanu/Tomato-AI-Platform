"""Use case for requesting a magic link for authentication."""

from datetime import datetime, timedelta
from typing import Protocol

from domain.entities.auth import MagicLink
from domain.events.auth import MagicLinkRequested
from domain.repositories.auth_repository import MagicLinkRepository
from domain.repositories.platform_user_repository import PlatformUserRepository
from shared.http.public_origin import (
    normalize_public_browser_origin,
    origin_from_magic_link_page_url,
)

from application.dto.auth_dto import MagicLinkRequestDTO, MagicLinkResponseDTO
from application.interfaces.auth_gateways import (
    PasswordHashingService,
    SecureTokenGenerator,
)
from application.services.device_context_service import DeviceContextService


class OutboxRepository(Protocol):
    """Protocol for outbox repository."""

    async def save(self, event: any) -> None:
        """Save event to outbox."""
        ...


class RequestMagicLinkUseCase:
    """
    Use case for requesting a magic link.

    Business rules:
    - Clean up any existing magic links for the email
    - Generate a cryptographically secure token
    - Store token hash (not plaintext)
    - Send email with magic link
    - Token expires in 15 minutes
    - Rate limiting is enforced at API layer
    """

    def __init__(
        self,
        magic_link_repository: MagicLinkRepository,
        platform_user_repository: PlatformUserRepository,
        outbox_repository: OutboxRepository,
        token_generator: SecureTokenGenerator,
        hashing_service: PasswordHashingService,
        device_context_service: DeviceContextService,
        magic_link_base_url: str,
        token_expiry_minutes: int = 15,
    ) -> None:
        """
        Initialize use case with dependencies.

        Args:
            magic_link_repository: Repository for magic links
            platform_user_repository: Repository for platform_user entities
            outbox_repository: Outbox repository for publishing events
            token_generator: Secure token generator
            hashing_service: Password hashing service
            device_context_service: Builds request-time fingerprint for magic-link binding
            magic_link_base_url: Base URL for magic links
            token_expiry_minutes: Token validity duration
        """
        self._magic_link_repo = magic_link_repository
        self._platform_user_repo = platform_user_repository
        self._outbox_repo = outbox_repository
        self._token_generator = token_generator
        self._hashing_service = hashing_service
        self._device_context_service = device_context_service
        self._magic_link_base_url = magic_link_base_url
        self._token_expiry_minutes = token_expiry_minutes

    async def execute(self, request: MagicLinkRequestDTO) -> MagicLinkResponseDTO:
        """
        Execute the magic link request use case.

        Args:
            request: Magic link request DTO

        Returns:
            Magic link response DTO

        Raises:
            ApplicationError: If magic link generation fails
        """
        email = request.email.lower().strip()

        # Clean up any existing magic links for this email
        await self._magic_link_repo.delete_by_email(email)

        # Generate secure token
        token = self._token_generator.generate(length=32)
        token_hash = self._hashing_service.hash(token)

        # Create magic link entity
        now = datetime.utcnow()
        expires_at = now + timedelta(minutes=self._token_expiry_minutes)

        # Check if user exists to associate user_id
        platform_user = await self._platform_user_repo.find_by_email(email)
        user_id = platform_user.id if platform_user else None

        bound_origin = normalize_public_browser_origin(
            request.client_origin
        ) or origin_from_magic_link_page_url(self._magic_link_base_url)

        rd = request.request_device
        hint_headers = (dict(rd.headers) if rd.headers else {}) if rd else {}
        request_fp = self._device_context_service.build_login_environment_fingerprint(
            user_agent=rd.user_agent if rd else None,
            ip_address=rd.ip_address if rd else None,
            headers=hint_headers,
        )

        magic_link = MagicLink(
            token_hash=token_hash,
            email=email,
            created_at=now,
            expires_at=expires_at,
            used=False,
            user_id=user_id,
            request_origin=bound_origin,
            request_device_fingerprint=request_fp,
        )

        # Save magic link
        await self._magic_link_repo.save(magic_link)

        # Build magic link URL
        magic_link_url = f"{self._magic_link_base_url}?token={token}"

        # Publish event to outbox for async email sending
        event = MagicLinkRequested.create(
            email=email,
            magic_link_url=magic_link_url,
            expires_in_minutes=self._token_expiry_minutes,
            user_id=str(user_id.value) if user_id else None,
        )
        await self._outbox_repo.save(event)

        return MagicLinkResponseDTO(
            message=(
                "If an account exists for this address, a sign-in link has been requested. "
                "It may take a minute to arrive."
            ),
            email=email,
            expires_in_minutes=self._token_expiry_minutes,
        )

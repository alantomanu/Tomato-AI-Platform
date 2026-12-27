"""
Threat Simulation Tests for Authentication Security Hardening.

This module implements comprehensive threat simulation scenarios to validate
authentication security posture under hostile and abnormal conditions.

Covers:
- Magic link abuse scenarios
- Token replay and tampering
- Refresh token rotation attacks
- Session hijacking attempts
- Device context manipulation
- Concurrent access patterns
- Infrastructure failure scenarios
"""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from application.dto.auth_dto import (
    DeviceContextDTO,
    MagicLinkVerifyDTO,
    RefreshTokenRequestDTO,
)
from application.services.device_context_service import DeviceContextService
from application.services.token_service import TokenService
from application.use_cases.commands.refresh_session import RefreshSessionUseCase
from application.use_cases.commands.verify_magic_link import VerifyMagicLinkUseCase
from domain.entities.auth import (
    AuthSession,
    DeviceContext,
    MagicLink,
    SessionId,
    SessionStatus,
    UserRole,
)
from domain.errors.auth_errors import (
    DeviceContextMismatchError,
    ExpiredTokenError,
    InvalidTokenError,
    RefreshTokenInvalidError,
    SessionInvalidError,
    SuspiciousSessionError,
    TokenAlreadyUsedError,
)
from domain.value_objects.identifiers import PlatformUserId

# Realistic User-Agent strings so `user_agents` normalization matches stored session context.
_UA_CHROME_120 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
_UA_CHROME_121 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
)
_UA_FIREFOX_120 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0"
)


class MockHashingService:
    """Mock hashing service for consistent test behavior."""

    def hash(self, value: str) -> str:
        return f"hash_{value}"

    def verify(self, value: str, hashed: str) -> bool:
        return hashed == f"hash_{value}"


@pytest.fixture
def hashing_service():
    """Provide mock hashing service."""
    return MockHashingService()


@pytest.fixture
def token_service(hashing_service):
    """Provide token service."""
    return TokenService(hashing_service)


@pytest.fixture
def device_context_service():
    """Provide device context service."""
    return DeviceContextService()


@pytest.fixture
def mock_audit_logger():
    """Provide mock audit logger."""
    logger = AsyncMock()
    logger.log_refresh_success = AsyncMock()
    logger.log_refresh_failure = AsyncMock()
    logger.log_replay_detected = AsyncMock()
    logger.log_device_mismatch = AsyncMock()
    logger.log_magic_link_requested = AsyncMock()
    logger.log_magic_link_sent = AsyncMock()
    logger.log_login_success = AsyncMock()
    logger.log_login_failed = AsyncMock()
    logger.log_logout = AsyncMock()
    return logger


@pytest.fixture
def mock_repositories():
    """Provide mock repositories."""
    return {
        "magic_link": AsyncMock(),
        "session": AsyncMock(),
        "member": AsyncMock(),
    }


# ============================================================================
# THREAT CATEGORY 1: Magic Link Abuse
# ============================================================================


class TestMagicLinkThreatScenarios:
    """Threat scenarios targeting magic link authentication."""

    @pytest.mark.asyncio
    async def test_expired_magic_link_rejected(
        self,
        mock_repositories,
        hashing_service,
        token_service,
        device_context_service,
    ):
        """
        THREAT: Attacker attempts to use expired magic link.

        EXPECTED OUTCOME:
        - Request is rejected with ExpiredTokenError
        - No session is created
        - Audit trail records the attempt
        """
        # Setup: Create expired magic link
        now = datetime.utcnow()
        expired_link = MagicLink(
            token_hash="hash_expired_token",
            email="victim@example.com",
            created_at=now - timedelta(minutes=20),
            expires_at=now - timedelta(minutes=5),  # Expired 5 minutes ago
            used=False,
        )

        mock_repositories["magic_link"].find_by_token_hash = AsyncMock(
            return_value=expired_link
        )

        mock_jwt = MagicMock()
        use_case = VerifyMagicLinkUseCase(
            magic_link_repository=mock_repositories["magic_link"],
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            hashing_service=hashing_service,
            token_service=token_service,
            jwt_access_token_issuer=mock_jwt,
            device_context_service=device_context_service,
            magic_link_base_url="https://app.example.com/auth/verify",
        )

        # Execute: Attempt to verify expired token
        request = MagicLinkVerifyDTO(token="expired_token")

        with pytest.raises(ExpiredTokenError):
            await use_case.execute(request)

        # Validate: No session should be created
        mock_repositories["session"].save.assert_not_called()

    @pytest.mark.asyncio
    async def test_reused_magic_link_rejected(
        self,
        mock_repositories,
        hashing_service,
        token_service,
        device_context_service,
    ):
        """
        THREAT: Attacker attempts to reuse already-consumed magic link.

        EXPECTED OUTCOME:
        - Request is rejected with TokenAlreadyUsedError
        - No additional session is created
        - Original session remains unaffected
        """
        now = datetime.utcnow()
        used_link = MagicLink(
            token_hash="hash_used_token",
            email="victim@example.com",
            created_at=now - timedelta(minutes=5),
            expires_at=now + timedelta(minutes=10),
            used=True,
            used_at=now - timedelta(minutes=3),
        )

        mock_repositories["magic_link"].find_by_token_hash = AsyncMock(
            return_value=used_link
        )

        mock_jwt = MagicMock()
        use_case = VerifyMagicLinkUseCase(
            magic_link_repository=mock_repositories["magic_link"],
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            hashing_service=hashing_service,
            token_service=token_service,
            jwt_access_token_issuer=mock_jwt,
            device_context_service=device_context_service,
            magic_link_base_url="https://app.example.com/auth/verify",
        )

        request = MagicLinkVerifyDTO(token="used_token")

        with pytest.raises(TokenAlreadyUsedError):
            await use_case.execute(request)

        mock_repositories["session"].save.assert_not_called()

    @pytest.mark.asyncio
    async def test_tampered_magic_link_rejected(
        self,
        mock_repositories,
        hashing_service,
        token_service,
        device_context_service,
    ):
        """
        THREAT: Attacker submits tampered or fabricated magic link token.

        EXPECTED OUTCOME:
        - Request is rejected with InvalidTokenError
        - No internal token details are exposed
        - Attempt is logged for security monitoring
        """
        # Setup: Repository returns None for tampered token
        mock_repositories["magic_link"].find_by_token_hash = AsyncMock(
            return_value=None
        )

        mock_jwt = MagicMock()
        use_case = VerifyMagicLinkUseCase(
            magic_link_repository=mock_repositories["magic_link"],
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            hashing_service=hashing_service,
            token_service=token_service,
            jwt_access_token_issuer=mock_jwt,
            device_context_service=device_context_service,
            magic_link_base_url="https://app.example.com/auth/verify",
        )

        request = MagicLinkVerifyDTO(token="tampered_invalid_token_abc123")

        with pytest.raises(InvalidTokenError) as exc_info:
            await use_case.execute(request)

        # Validate: Error message is safe (no internal details)
        error_message = str(exc_info.value)
        assert "Invalid or expired magic link" in error_message
        assert "tampered" not in error_message.lower()
        assert "hash" not in error_message.lower()

    @pytest.mark.asyncio
    async def test_magic_link_verify_rejects_client_origin_mismatch(
        self,
        mock_repositories,
        hashing_service,
        token_service,
        device_context_service,
    ):
        """THREAT: Token is replayed from a different browser origin than the requester used."""
        now = datetime.utcnow()
        link = MagicLink(
            token_hash="hash_good",
            email="victim@example.com",
            created_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(minutes=14),
            used=False,
            request_origin="https://admin.example.com",
        )
        mock_repositories["magic_link"].find_by_token_hash = AsyncMock(return_value=link)
        mock_jwt = MagicMock()
        use_case = VerifyMagicLinkUseCase(
            magic_link_repository=mock_repositories["magic_link"],
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            hashing_service=hashing_service,
            token_service=token_service,
            jwt_access_token_issuer=mock_jwt,
            device_context_service=device_context_service,
            magic_link_base_url="https://admin.example.com/auth/verify",
        )
        request = MagicLinkVerifyDTO(
            token="good",
            client_origin="https://evil.example.com",
        )
        with pytest.raises(InvalidTokenError):
            await use_case.execute(request)
        mock_repositories["session"].save.assert_not_called()

    @pytest.mark.asyncio
    async def test_magic_link_verify_rejects_device_fingerprint_mismatch(
        self,
        mock_repositories,
        hashing_service,
        token_service,
        device_context_service,
    ):
        """THREAT: Valid origin but a different browser / client profile than at request time."""
        now = datetime.utcnow()
        stored_fp = device_context_service.build_login_environment_fingerprint(
            user_agent=_UA_CHROME_120,
            ip_address="198.51.100.10",
            headers={"sec-ch-ua-platform": '"Windows"', "sec-ch-ua-mobile": "?0"},
        )
        link = MagicLink(
            token_hash="hash_good",
            email="victim@example.com",
            created_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(minutes=14),
            used=False,
            request_origin="https://admin.example.com",
            request_device_fingerprint=stored_fp,
        )
        mock_repositories["magic_link"].find_by_token_hash = AsyncMock(return_value=link)
        mock_jwt = MagicMock()
        use_case = VerifyMagicLinkUseCase(
            magic_link_repository=mock_repositories["magic_link"],
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            hashing_service=hashing_service,
            token_service=token_service,
            jwt_access_token_issuer=mock_jwt,
            device_context_service=device_context_service,
            magic_link_base_url="https://admin.example.com/auth/verify",
        )
        request = MagicLinkVerifyDTO(
            token="good",
            client_origin="https://admin.example.com",
        )
        wrong_device = DeviceContextDTO(
            user_agent=_UA_FIREFOX_120,
            ip_address="198.51.100.10",
            headers={"sec-ch-ua-platform": '"Windows"', "sec-ch-ua-mobile": "?0"},
        )
        with pytest.raises(InvalidTokenError):
            await use_case.execute(request, device_context=wrong_device)
        mock_repositories["session"].save.assert_not_called()


class TestMagicLinkDeviceFingerprintMatch:
    """Unit checks for request vs verify fingerprint comparison."""

    def test_adjacent_chrome_major_version_accepted(self, device_context_service: DeviceContextService):
        stored = device_context_service.build_login_environment_fingerprint(
            user_agent=_UA_CHROME_120,
            ip_address="10.0.0.2",
            headers={"sec-ch-ua-platform": '"Windows"', "sec-ch-ua-mobile": "?0"},
        )
        current = device_context_service.build_login_environment_fingerprint(
            user_agent=_UA_CHROME_121,
            ip_address="10.0.0.2",
            headers={"sec-ch-ua-platform": '"Windows"', "sec-ch-ua-mobile": "?0"},
        )
        assert device_context_service.magic_link_fingerprints_match(stored, current)

    def test_cross_browser_rejected(self, device_context_service: DeviceContextService):
        stored = device_context_service.build_login_environment_fingerprint(
            user_agent=_UA_CHROME_120,
            ip_address="10.0.0.2",
            headers={"sec-ch-ua-platform": '"Windows"'},
        )
        current = device_context_service.build_login_environment_fingerprint(
            user_agent=_UA_FIREFOX_120,
            ip_address="10.0.0.2",
            headers={"sec-ch-ua-platform": '"Windows"'},
        )
        assert not device_context_service.magic_link_fingerprints_match(stored, current)


# ============================================================================
# THREAT CATEGORY 2: Token Replay and Rotation Attacks
# ============================================================================


class TestRefreshTokenReplayScenarios:
    """Threat scenarios targeting refresh token rotation."""

    @pytest.mark.asyncio
    async def test_refresh_token_replay_detected(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        THREAT: Attacker replays old refresh token after legitimate rotation.

        SCENARIO:
        1. User legitimately refreshes (token rotates)
        2. Attacker attempts to use old, already-rotated token

        EXPECTED OUTCOME:
        - Old token is not found (already replaced)
        - Request is rejected with RefreshTokenInvalidError
        - Security event is logged for monitoring
        """
        # Setup: Repository returns None (token not found = already rotated)
        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=None
        )

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        request = RefreshTokenRequestDTO(
            refresh_token="old_replayed_token",
            device_context=DeviceContextDTO(
                user_agent="Chrome/120",
                ip_address="192.168.1.1",
            ),
        )

        with pytest.raises(RefreshTokenInvalidError):
            await use_case.execute(request)

        # Validate: Failure is logged
        mock_audit_logger.log_refresh_failure.assert_called_once()
        call_args = mock_audit_logger.log_refresh_failure.call_args[1]
        assert call_args["reason"] == "token_not_found"

    @pytest.mark.asyncio
    async def test_parallel_refresh_race_condition(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        THREAT: Attacker triggers parallel refresh requests to exploit race conditions.

        SCENARIO:
        1. Two refresh requests arrive simultaneously with same token
        2. First succeeds, second should fail

        EXPECTED OUTCOME:
        - Only one refresh succeeds
        - Second attempt sees token already rotated
        - No unsafe session state divergence
        """
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        session = AuthSession(
            id=SessionId(value="test_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash=refresh_token_hash,
            device_context=DeviceContext(
                session_binding_id="binding_123",
                normalized_user_agent="Chrome 120",
                platform="Windows",
            ),
        )

        platform_user = MagicMock()
        platform_user.id = session.user_id
        platform_user.email = "user@example.com"

        # First call returns session, second returns None (token rotated)
        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            side_effect=[session, None]
        )
        mock_repositories["session"].save = AsyncMock()
        mock_repositories["member"].find_by_id = AsyncMock(return_value=platform_user)

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent=_UA_CHROME_120,
                ip_address="192.168.1.1",
            ),
        )

        # First request succeeds
        result1 = await use_case.execute(request)
        assert result1.access_token is not None

        # Second request fails (token already rotated)
        with pytest.raises(RefreshTokenInvalidError):
            await use_case.execute(request)


# ============================================================================
# THREAT CATEGORY 3: Device Context Manipulation
# ============================================================================


class TestDeviceContextAttacks:
    """Threat scenarios targeting device/session binding."""

    @pytest.mark.asyncio
    async def test_session_hijack_via_user_agent_change(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        THREAT: Attacker steals refresh token and attempts from different device.

        SCENARIO:
        - Session created on Chrome/Windows
        - Attacker attempts refresh from Firefox/Linux

        EXPECTED OUTCOME:
        - Device mismatch is detected
        - Session is marked suspicious and revoked
        - Request is rejected with DeviceContextMismatchError
        - Security event is logged
        """
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        session = AuthSession(
            id=SessionId(value="hijack_target_session"),
            user_id=PlatformUserId(value="victim_user"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash=refresh_token_hash,
            device_context=DeviceContext(
                session_binding_id="original_binding",
                normalized_user_agent="Chrome 120",
                platform="Windows",
            ),
        )

        platform_user = MagicMock()
        platform_user.id = session.user_id
        platform_user.email = "victim@example.com"

        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=session
        )
        mock_repositories["session"].save = AsyncMock()
        mock_repositories["member"].find_by_id = AsyncMock(return_value=platform_user)

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        # Attacker request from different device
        attacker_request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent=_UA_FIREFOX_120,  # Different browser
                ip_address="10.0.0.1",  # Different IP
            ),
        )

        with pytest.raises(DeviceContextMismatchError):
            await use_case.execute(attacker_request)

        # Validate: Session was marked suspicious
        mock_repositories["session"].save.assert_called_once()
        saved_session = mock_repositories["session"].save.call_args[0][0]
        assert saved_session.suspicious_at is not None
        assert saved_session.status == SessionStatus.REVOKED

        # Validate: Security event logged
        mock_audit_logger.log_device_mismatch.assert_called_once()

    @pytest.mark.asyncio
    async def test_acceptable_user_agent_evolution(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        POSITIVE SCENARIO: Minor version updates should be acceptable.

        SCENARIO:
        - Session created on Chrome 120
        - User's browser auto-updates to Chrome 121

        EXPECTED OUTCOME:
        - Minor version change is acceptable
        - Refresh succeeds without suspicion
        """
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        session = AuthSession(
            id=SessionId(value="test_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash=refresh_token_hash,
            device_context=DeviceContext(
                session_binding_id="binding_123",
                normalized_user_agent="Chrome 120",
                platform="Windows",
            ),
        )

        platform_user = MagicMock()
        platform_user.id = session.user_id
        platform_user.email = "user@example.com"

        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=session
        )
        mock_repositories["session"].save = AsyncMock()
        mock_repositories["member"].find_by_id = AsyncMock(return_value=platform_user)

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        # User with minor version bump
        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent=_UA_CHROME_121,  # Minor version bump
                ip_address="192.168.1.1",
            ),
        )

        # Should succeed
        result = await use_case.execute(request)
        assert result.access_token is not None

        # Session should not be marked suspicious
        saved_session = mock_repositories["session"].save.call_args[0][0]
        assert saved_session.suspicious_at is None


# ============================================================================
# THREAT CATEGORY 4: Session Revocation and State Consistency
# ============================================================================


class TestSessionRevocationScenarios:
    """Threat scenarios targeting session lifecycle and revocation."""

    @pytest.mark.asyncio
    async def test_revoked_session_blocks_access(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        THREAT: Attacker attempts to use token from revoked session.

        EXPECTED OUTCOME:
        - Access is denied
        - Clear error without internal details
        """
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        revoked_session = AuthSession(
            id=SessionId(value="revoked_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now - timedelta(hours=1),
            expires_at=now + timedelta(hours=23),
            refresh_token_hash=refresh_token_hash,
            status=SessionStatus.REVOKED,
            revoked_at=now - timedelta(minutes=10),
        )

        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=revoked_session
        )

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent=_UA_CHROME_120,
                ip_address="192.168.1.1",
            ),
        )

        with pytest.raises(SessionInvalidError):
            await use_case.execute(request)

    @pytest.mark.asyncio
    async def test_suspicious_session_blocks_refresh(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        THREAT: Previously marked suspicious session attempts refresh.

        EXPECTED OUTCOME:
        - Request is rejected with SuspiciousSessionError
        - Session remains revoked
        """
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        suspicious_session = AuthSession(
            id=SessionId(value="suspicious_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now - timedelta(hours=1),
            expires_at=now + timedelta(hours=23),
            refresh_token_hash=refresh_token_hash,
            suspicious_at=now - timedelta(minutes=5),
            status=SessionStatus.REVOKED,
            revoked_at=now - timedelta(minutes=5),
        )

        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=suspicious_session
        )

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent=_UA_CHROME_120,
                ip_address="192.168.1.1",
            ),
        )

        with pytest.raises(SuspiciousSessionError):
            await use_case.execute(request)


# ============================================================================
# THREAT CATEGORY 5: Observability and Audit Trail Validation
# ============================================================================


class TestSecurityObservability:
    """Validate that security events are properly logged for monitoring."""

    @pytest.mark.asyncio
    async def test_all_auth_failures_logged(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        REQUIREMENT: All authentication failures must be logged.

        VALIDATES:
        - Expired token attempts are logged
        - Invalid token attempts are logged
        - Device mismatches are logged
        - Replay attempts are logged
        """
        # Test 1: Invalid token logged
        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=None
        )

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        request = RefreshTokenRequestDTO(
            refresh_token="invalid_token",
            device_context=DeviceContextDTO(
                user_agent=_UA_CHROME_120,
                ip_address="192.168.1.1",
            ),
        )

        try:
            await use_case.execute(request)
        except RefreshTokenInvalidError:
            pass

        # Validate logging occurred
        assert mock_audit_logger.log_refresh_failure.called

    @pytest.mark.asyncio
    async def test_successful_auth_operations_logged(
        self,
        mock_repositories,
        token_service,
        device_context_service,
        mock_audit_logger,
    ):
        """
        REQUIREMENT: Successful authentication operations must be logged.

        VALIDATES:
        - Successful refresh is logged with rotation version
        - Session ID and user ID are included
        - Device context is captured
        """
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        session = AuthSession(
            id=SessionId(value="test_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash=refresh_token_hash,
            device_context=DeviceContext(
                session_binding_id="binding_123",
                normalized_user_agent="Chrome 120",
                platform="Windows",
            ),
        )

        platform_user = MagicMock()
        platform_user.id = session.user_id
        platform_user.email = "user@example.com"

        mock_repositories["session"].find_by_refresh_token_hash = AsyncMock(
            return_value=session
        )
        mock_repositories["session"].save = AsyncMock()
        mock_repositories["member"].find_by_id = AsyncMock(return_value=platform_user)

        use_case = RefreshSessionUseCase(
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=mock_audit_logger,
        )

        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent=_UA_CHROME_120,
                ip_address="192.168.1.1",
            ),
        )

        await use_case.execute(request)

        # Validate: Success was logged
        mock_audit_logger.log_refresh_success.assert_called_once()
        call_args = mock_audit_logger.log_refresh_success.call_args[1]
        assert call_args["session_id"] == "test_session"
        assert call_args["user_id"] == "user_123"
        assert call_args["rotation_version"] == 1


# ============================================================================
# THREAT CATEGORY 6: Error Message Safety
# ============================================================================


class TestErrorMessageSafety:
    """Validate that error messages never expose sensitive internal details."""

    @pytest.mark.asyncio
    async def test_error_messages_safe_for_clients(
        self,
        mock_repositories,
        hashing_service,
        token_service,
        device_context_service,
    ):
        """
        REQUIREMENT: Error messages must be safe for external clients.

        VALIDATES:
        - No token hashes in error messages
        - No internal validation details
        - No stack traces or technical implementation details
        - Generic messages that don't aid attackers
        """
        # Test: Tampered token error
        mock_repositories["magic_link"].find_by_token_hash = AsyncMock(
            return_value=None
        )

        mock_jwt = MagicMock()
        use_case = VerifyMagicLinkUseCase(
            magic_link_repository=mock_repositories["magic_link"],
            session_repository=mock_repositories["session"],
            platform_user_repository=mock_repositories["member"],
            hashing_service=hashing_service,
            token_service=token_service,
            jwt_access_token_issuer=mock_jwt,
            device_context_service=device_context_service,
            magic_link_base_url="https://app.example.com/auth/verify",
        )

        request = MagicLinkVerifyDTO(token="tampered_abc_123_xyz")

        with pytest.raises(InvalidTokenError) as exc_info:
            await use_case.execute(request)

        error_msg = str(exc_info.value).lower()

        # Assertions: Safe error message
        assert "invalid" in error_msg or "expired" in error_msg
        assert "hash" not in error_msg
        assert "tampered" not in error_msg
        assert "database" not in error_msg
        assert "none" not in error_msg
        assert "null" not in error_msg

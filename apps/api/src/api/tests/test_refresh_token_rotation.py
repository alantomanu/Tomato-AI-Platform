"""Tests for refresh token rotation, replay detection, and device binding."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from application.dto.auth_dto import DeviceContextDTO, RefreshTokenRequestDTO
from application.services.audit_logger import AuditLogger
from application.services.device_context_service import DeviceContextData, DeviceContextService
from application.services.token_service import TokenService
from application.use_cases.commands.refresh_session import RefreshSessionUseCase
from domain.entities.auth import AuthSession, DeviceContext, SessionId, SessionStatus, UserRole
from domain.errors.auth_errors import (
    DeviceContextMismatchError,
    RefreshTokenInvalidError,
    SessionExpiredError,
    SuspiciousSessionError,
)
from domain.value_objects.identifiers import PlatformUserId


class MockHashingService:
    """Mock hashing service for tests."""

    def hash(self, value: str) -> str:
        """Return a simple hash for testing."""
        return f"hash_{value}"

    def verify(self, value: str, hashed: str) -> bool:
        """Verify hash."""
        return hashed == f"hash_{value}"


class TestRefreshTokenRotation:
    """Test suite for refresh token rotation."""

    @pytest.fixture
    def hashing_service(self):
        """Create mock hashing service."""
        return MockHashingService()

    @pytest.fixture
    def token_service(self, hashing_service):
        """Create token service."""
        return TokenService(hashing_service)

    @pytest.fixture
    def device_context_service(self):
        """Create device context service."""
        return DeviceContextService()

    @pytest.fixture
    def audit_logger(self):
        """Create mock audit logger."""
        logger = AsyncMock(spec=AuditLogger)
        return logger

    @pytest.fixture
    def session_repository(self):
        """Create mock session repository."""
        return AsyncMock()

    @pytest.fixture
    def platform_user_repository(self):
        """Create mock platform_user repository."""
        return AsyncMock()

    @pytest.fixture
    def refresh_use_case(
        self,
        session_repository,
        platform_user_repository,
        token_service,
        device_context_service,
        audit_logger
    ):
        """Create refresh session use case."""
        return RefreshSessionUseCase(
            session_repository=session_repository,
            platform_user_repository=platform_user_repository,
            token_service=token_service,
            device_context_service=device_context_service,
            audit_logger=audit_logger,
            access_token_expire_minutes=15,
            refresh_token_expire_days=7,
        )

    @pytest.fixture
    def valid_session(self, token_service):
        """Create a valid session with refresh token."""
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        device_context = DeviceContext(
            session_binding_id="test_binding_123",
            normalized_user_agent="Chrome 120",
            platform="Windows",
            risk_score=0.1,
        )

        session = AuthSession(
            id=SessionId(value="test_session_123"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash=refresh_token_hash,
            device_context=device_context,
            last_activity=now,
        )

        return session, refresh_token

    @pytest.mark.asyncio
    async def test_successful_refresh_rotation(
        self,
        refresh_use_case,
        session_repository,
        platform_user_repository,
        valid_session,
        audit_logger,
    ):
        """Test successful refresh token rotation."""
        session, refresh_token = valid_session
        previous_refresh_hash = session.refresh_token_hash

        # Mock repository responses
        session_repository.find_by_refresh_token_hash = AsyncMock(return_value=session)
        session_repository.save = AsyncMock()

        platform_user = MagicMock()
        platform_user.id = session.user_id
        platform_user.email = "test@example.com"
        platform_user_repository.find_by_id = AsyncMock(return_value=platform_user)

        # Create request
        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
                ip_address="192.168.1.1",
            ),
        )

        # Execute
        result = await refresh_use_case.execute(request)

        # Assertions
        assert result.session_id == session.id.value
        assert result.access_token is not None
        assert result.refresh_token is not None
        assert result.refresh_token != refresh_token  # Token was rotated
        assert result.expires_in_seconds == 15 * 60

        # Session was saved with updated refresh token
        session_repository.save.assert_called_once()
        saved_session = session_repository.save.call_args[0][0]
        assert saved_session.rotation_version == 1
        assert saved_session.refresh_token_hash != previous_refresh_hash

        # Audit log was called
        audit_logger.log_refresh_success.assert_called_once()

    @pytest.mark.asyncio
    async def test_refresh_with_invalid_token(
        self,
        refresh_use_case,
        session_repository,
        audit_logger,
    ):
        """Test refresh with invalid token fails."""
        # Mock repository to return None (token not found)
        session_repository.find_by_refresh_token_hash = AsyncMock(return_value=None)

        request = RefreshTokenRequestDTO(
            refresh_token="invalid_token",
            device_context=DeviceContextDTO(
                user_agent="Chrome",
                ip_address="192.168.1.1",
            ),
        )

        # Execute and expect error
        with pytest.raises(RefreshTokenInvalidError):
            await refresh_use_case.execute(request)

        # Audit log was called for failure
        audit_logger.log_refresh_failure.assert_called_once()

    @pytest.mark.asyncio
    async def test_refresh_with_expired_session(
        self,
        refresh_use_case,
        session_repository,
        token_service,
    ):
        """Test refresh with expired session fails."""
        # Create expired session
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        expired_session = AuthSession(
            id=SessionId(value="expired_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now - timedelta(days=2),
            expires_at=now - timedelta(hours=1),  # Expired
            refresh_token_hash=refresh_token_hash,
        )

        session_repository.find_by_refresh_token_hash = AsyncMock(return_value=expired_session)

        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent="Chrome",
                ip_address="192.168.1.1",
            ),
        )

        # Execute and expect error
        with pytest.raises(SessionExpiredError):
            await refresh_use_case.execute(request)

    @pytest.mark.asyncio
    async def test_refresh_with_suspicious_session(
        self,
        refresh_use_case,
        session_repository,
        token_service,
    ):
        """Test refresh with suspicious session fails."""
        now = datetime.utcnow()
        refresh_token, refresh_token_hash = token_service.generate_refresh_token()

        suspicious_session = AuthSession(
            id=SessionId(value="suspicious_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash=refresh_token_hash,
            suspicious_at=now - timedelta(minutes=5),  # Marked suspicious
        )

        session_repository.find_by_refresh_token_hash = AsyncMock(return_value=suspicious_session)

        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent="Chrome",
                ip_address="192.168.1.1",
            ),
        )

        # Execute and expect error
        with pytest.raises(SuspiciousSessionError):
            await refresh_use_case.execute(request)

    @pytest.mark.asyncio
    async def test_device_context_mismatch(
        self,
        refresh_use_case,
        session_repository,
        platform_user_repository,
        valid_session,
        audit_logger,
    ):
        """Test refresh with mismatched device context fails."""
        session, refresh_token = valid_session

        session_repository.find_by_refresh_token_hash = AsyncMock(return_value=session)
        session_repository.save = AsyncMock()

        platform_user = MagicMock()
        platform_user.id = session.user_id
        platform_user.email = "test@example.com"
        platform_user_repository.find_by_id = AsyncMock(return_value=platform_user)

        # Create request with different user agent (device mismatch)
        request = RefreshTokenRequestDTO(
            refresh_token=refresh_token,
            device_context=DeviceContextDTO(
                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0) Safari/604.1",  # Different device
                ip_address="192.168.1.1",
            ),
        )

        # Execute and expect error
        with pytest.raises(DeviceContextMismatchError):
            await refresh_use_case.execute(request)

        # Session was marked suspicious
        session_repository.save.assert_called_once()

        # Audit log was called
        audit_logger.log_device_mismatch.assert_called_once()


class TestDeviceContextService:
    """Test suite for device context service."""

    @pytest.fixture
    def service(self):
        """Create device context service."""
        return DeviceContextService()

    def test_generate_binding_id(self, service):
        """Test session binding ID generation."""
        binding_id1 = service.generate_session_binding_id()
        binding_id2 = service.generate_session_binding_id()

        assert binding_id1 != binding_id2
        assert len(binding_id1) > 32

    def test_extract_device_context(self, service):
        """Test device context extraction."""
        context = service.extract_from_request(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.6099.129",
            ip_address="192.168.1.1",
        )

        assert context.session_binding_id is not None
        assert context.normalized_user_agent == "Chrome 120"
        assert context.platform == "Windows"
        assert 0.0 <= context.risk_score <= 1.0

    def test_validate_matching_context(self, service):
        """Test device context validation with matching context."""
        original = DeviceContextData(
            session_binding_id="test_123",
            normalized_user_agent="Chrome 120",
            platform="Windows",
        )

        request_context = {
            "session_binding_id": "test_123",
            "normalized_user_agent": "Chrome 120",
            "platform": "Windows",
        }

        is_valid, reason = service.validate_context_match(original, request_context)

        assert is_valid is True
        assert reason is None

    def test_validate_mismatched_binding_id(self, service):
        """Test device context validation with mismatched binding ID."""
        original = DeviceContextData(
            session_binding_id="test_123",
            normalized_user_agent="Chrome 120",
        )

        request_context = {
            "session_binding_id": "different_456",  # Mismatch
            "normalized_user_agent": "Chrome 120",
        }

        is_valid, reason = service.validate_context_match(original, request_context)

        assert is_valid is False
        assert reason == "session_binding_mismatch"

    def test_validate_acceptable_ua_change(self, service):
        """Test that minor UA changes are acceptable."""
        original_ua = "Chrome 120"
        new_ua = "Chrome 121"  # Minor version bump

        is_acceptable = service._is_acceptable_ua_change(original_ua, new_ua)

        assert is_acceptable is True

    def test_validate_unacceptable_ua_change(self, service):
        """Test that major UA changes are rejected."""
        original_ua = "Chrome 120"
        new_ua = "Firefox 120"  # Different browser

        is_acceptable = service._is_acceptable_ua_change(original_ua, new_ua)

        assert is_acceptable is False


class TestDomainEntities:
    """Test suite for domain entity behavior."""

    def test_session_rotation(self):
        """Test refresh token rotation."""
        now = datetime.utcnow()
        session = AuthSession(
            id=SessionId(value="test_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            refresh_token_hash="old_hash",
            rotation_version=0,
        )

        # Rotate token
        session.rotate_refresh_token("new_hash", now)

        assert session.refresh_token_hash == "new_hash"
        assert session.rotation_version == 1
        assert session.last_rotated_at == now

    def test_mark_suspicious(self):
        """Test marking session suspicious."""
        now = datetime.utcnow()
        session = AuthSession(
            id=SessionId(value="test_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now + timedelta(hours=24),
        )

        # Mark suspicious
        session.mark_suspicious(now, reason="replay_detected")

        assert session.suspicious_at == now
        assert session.revoked_at == now
        assert session.status == SessionStatus.REVOKED
        assert not session.is_valid(now)

    def test_device_context_validation(self):
        """Test device context validation in session entity."""
        device_context = DeviceContext(
            session_binding_id="test_123",
            normalized_user_agent="Chrome 120",
            platform="Windows",
        )

        session = AuthSession(
            id=SessionId(value="test_session"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(hours=24),
            device_context=device_context,
        )

        # Matching context
        matching_context = DeviceContext(
            session_binding_id="test_123",
            normalized_user_agent="Chrome 120",
            platform="Windows",
        )
        assert session.validate_device_context(matching_context) is True

        # Mismatched context
        mismatched_context = DeviceContext(
            session_binding_id="different_456",
            normalized_user_agent="Chrome 120",
            platform="Windows",
        )
        assert session.validate_device_context(mismatched_context) is False

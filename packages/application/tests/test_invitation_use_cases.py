"""Integration tests for invitation use cases."""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from domain.entities.invitation import InvitationId, InviteeRole
from domain.value_objects.identifiers import PlatformUserId

from application.use_cases.commands.create_invitation import (
    CreateInvitationCommand,
    CreateInvitationUseCase,
)
from application.use_cases.commands.revoke_invitation import (
    RevokeInvitationCommand,
    RevokeInvitationUseCase,
)

_TENANT = uuid.UUID("d0000000-0000-4000-8000-000000000001")


@pytest.fixture
def mock_invitation_repo():
    """Mock invitation repository."""
    return AsyncMock()


@pytest.fixture
def mock_platform_user_repo():
    """Mock platform_user repository."""
    return AsyncMock()


@pytest.fixture
def mock_event_publisher():
    """Mock event publisher."""
    return AsyncMock()


class TestCreateInvitationUseCase:
    """Tests for CreateInvitationUseCase."""

    @pytest.mark.asyncio
    async def test_create_invitation_success(
        self,
        mock_invitation_repo,
        mock_event_publisher,
    ):
        """Test successful invitation creation."""
        mock_invitation_repo.count_pending_by_email.return_value = 0

        use_case = CreateInvitationUseCase(
            invitation_repository=mock_invitation_repo,
            event_publisher=mock_event_publisher,
        )

        command = CreateInvitationCommand(
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=PlatformUserId("usr_admin123"),
            invited_by_role="admin",
            tenant_id=_TENANT,
            expires_in_days=7,
        )

        result = await use_case.execute(command, datetime.utcnow())

        assert result.email == "user@example.com"
        assert result.token is not None
        assert len(result.token) >= 32
        mock_invitation_repo.save.assert_called_once()
        mock_event_publisher.publish.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_invitation_non_admin_raises_error(
        self,
        mock_invitation_repo,
        mock_event_publisher,
    ):
        """Test that non-admin cannot create invitation."""
        use_case = CreateInvitationUseCase(
            invitation_repository=mock_invitation_repo,
            event_publisher=mock_event_publisher,
        )

        command = CreateInvitationCommand(
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=PlatformUserId("usr_member123"),
            invited_by_role="member",  # Not admin
            tenant_id=_TENANT,
            expires_in_days=7,
        )

        with pytest.raises(ValueError, match="Only administrators"):
            await use_case.execute(command, datetime.utcnow())

    @pytest.mark.asyncio
    async def test_create_invitation_duplicate_email_raises_error(
        self,
        mock_invitation_repo,
        mock_event_publisher,
    ):
        """Test that duplicate email raises error."""
        mock_invitation_repo.count_pending_by_email.return_value = 1  # Already has invitation

        use_case = CreateInvitationUseCase(
            invitation_repository=mock_invitation_repo,
            event_publisher=mock_event_publisher,
        )

        command = CreateInvitationCommand(
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=PlatformUserId("usr_admin123"),
            invited_by_role="admin",
            tenant_id=_TENANT,
            expires_in_days=7,
        )

        with pytest.raises(ValueError, match="already has a pending invitation"):
            await use_case.execute(command, datetime.utcnow())


class TestRevokeInvitationUseCase:
    """Tests for RevokeInvitationUseCase."""

    @pytest.mark.asyncio
    async def test_revoke_invitation_success(
        self,
        mock_invitation_repo,
        mock_event_publisher,
    ):
        """Test successful invitation revocation."""
        from domain.entities.invitation import Invitation

        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=_TENANT,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
        )

        mock_invitation_repo.find_by_id.return_value = invitation

        use_case = RevokeInvitationUseCase(
            invitation_repository=mock_invitation_repo,
            event_publisher=mock_event_publisher,
        )

        command = RevokeInvitationCommand(
            invitation_id=str(invitation_id),
            revoked_by=invited_by,
            revoked_by_role="admin",
            reason="Test revocation",
        )

        result = await use_case.execute(command, current_time)

        assert result.invitation_id == str(invitation_id)
        mock_invitation_repo.save.assert_called_once()
        mock_event_publisher.publish.assert_called_once()

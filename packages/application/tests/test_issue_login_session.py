"""Tests for IssueLoginSessionUseCase."""

from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pytest
from domain.entities.platform_user import PlatformUser, PlatformUserStatus
from domain.value_objects.identifiers import PlatformUserId

from application.services.device_context_service import DeviceContextService
from application.services.token_service import TokenService
from application.use_cases.commands.issue_login_session import IssueLoginSessionUseCase


class _StubHashing:
    def hash(self, value: str) -> str:
        return f"h_{value}"


@pytest.mark.asyncio
async def test_revokes_prior_sessions_before_saving_new_session() -> None:
    call_order: list[str] = []

    async def revoke_side(user_id: PlatformUserId, revoked_at: datetime) -> int:
        call_order.append("revoke")
        assert user_id == platform_user.id
        return 2

    async def save_side(_session: object) -> None:
        call_order.append("save")

    session_repo = AsyncMock()
    session_repo.revoke_all_for_user.side_effect = revoke_side
    session_repo.save.side_effect = save_side

    platform_user_repo = AsyncMock()
    platform_user_repo.assigned_roles_for.return_value = ["admin"]
    platform_user_repo.update_last_login = AsyncMock()

    platform_user = PlatformUser(
        id=PlatformUserId(value=str(uuid.uuid4())),
        name="Ops",
        email="ops@example.com",
        status=PlatformUserStatus.ACTIVE,
        created_at=datetime(2024, 1, 1),
    )

    token_service = TokenService(_StubHashing())
    jwt_issuer = Mock()
    jwt_issuer.generate_jwt.return_value = "access-jwt"

    use_case = IssueLoginSessionUseCase(
        session_repository=session_repo,
        platform_user_repository=platform_user_repo,
        token_service=token_service,
        device_context_service=DeviceContextService(),
        jwt_access_token_issuer=jwt_issuer,
        outbox_repository=None,
        session_expiry_hours=24,
        super_admin_public_name=None,
    )

    await use_case.execute(platform_user, None)

    assert call_order == ["revoke", "save"]
    session_repo.revoke_all_for_user.assert_awaited_once()
    platform_user_repo.update_last_login.assert_awaited_once_with(platform_user.id)

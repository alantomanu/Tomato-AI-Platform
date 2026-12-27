"""Tests for domain entities."""

from datetime import datetime

import pytest

from domain.entities import PlatformUser, PlatformUserStatus
from domain.value_objects import PlatformUserId


class TestPlatformUser:
    def test_platform_user_creation(self) -> None:
        platform_user = PlatformUser(
            id=PlatformUserId("user-123"),
            name="Dr. Jane Smith",
            email="jane@university.edu",
            status=PlatformUserStatus.ACTIVE,
            created_at=datetime.now(),
        )
        assert platform_user.name == "Dr. Jane Smith"
        assert platform_user.status == PlatformUserStatus.ACTIVE

    def test_platform_user_validation(self) -> None:
        with pytest.raises(ValueError, match="name cannot be empty"):
            PlatformUser(
                id=PlatformUserId("user-123"),
                name="",
                email="jane@university.edu",
                status=PlatformUserStatus.ACTIVE,
                created_at=datetime.now(),
            )

        with pytest.raises(ValueError, match="must have a valid email"):
            PlatformUser(
                id=PlatformUserId("user-123"),
                name="Dr. Jane Smith",
                email="invalid-email",
                status=PlatformUserStatus.ACTIVE,
                created_at=datetime.now(),
            )

    def test_platform_user_status_transitions(self) -> None:
        platform_user = PlatformUser(
            id=PlatformUserId("user-123"),
            name="Dr. Jane Smith",
            email="jane@university.edu",
            status=PlatformUserStatus.ACTIVE,
            created_at=datetime.now(),
        )

        platform_user.suspend()
        assert platform_user.status == PlatformUserStatus.SUSPENDED

        platform_user.activate()
        assert platform_user.status == PlatformUserStatus.ACTIVE

        platform_user.deactivate()
        assert platform_user.status == PlatformUserStatus.INACTIVE

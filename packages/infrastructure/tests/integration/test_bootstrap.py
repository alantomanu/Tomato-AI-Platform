"""
Integration tests for bootstrap functionality.
"""

import pytest

from infrastructure.bootstrap_support.container import InfrastructureContainer
from infrastructure.config.settings import InfrastructureSettings

pytestmark = pytest.mark.integration


class TestInfrastructureContainer:
    """Test infrastructure container."""

    def test_container_configuration(self) -> None:
        """Test container configuration."""
        settings = InfrastructureSettings.load()
        container = InfrastructureContainer()
        container.configure(settings)

        assert container.settings is not None
        assert container.factory is not None

    def test_container_singleton(self) -> None:
        """Test container singleton pattern."""
        container1 = InfrastructureContainer()
        container2 = InfrastructureContainer()

        assert container1 is container2

    def test_get_file_storage(self) -> None:
        """Test getting file storage from container."""
        settings = InfrastructureSettings.load()
        container = InfrastructureContainer()
        container.configure(settings)

        storage = container.get_file_storage()

        assert storage is not None
        # Should return same instance on subsequent calls
        assert storage is container.get_file_storage()

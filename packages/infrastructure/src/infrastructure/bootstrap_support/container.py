"""
Dependency injection container for infrastructure components.
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.bootstrap_support.factory import InfrastructureFactory
from infrastructure.config.settings import InfrastructureSettings


class InfrastructureContainer:
    """Singleton-style container for infrastructure components."""

    _instance: "InfrastructureContainer | None" = None
    _initialized: bool = False

    def __new__(cls) -> "InfrastructureContainer":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if not self._initialized:
            self.settings: InfrastructureSettings | None = None
            self.factory: InfrastructureFactory | None = None
            self._cache: dict[str, Any] = {}
            self._initialized = True

    def configure(self, settings: InfrastructureSettings | None = None) -> None:
        self.settings = settings or InfrastructureSettings.load()
        self.factory = InfrastructureFactory(self.settings)
        self._cache.clear()

    def get_event_publisher(self) -> Any:
        if "event_publisher" not in self._cache:
            if not self.factory:
                raise RuntimeError("Container not configured")
            self._cache["event_publisher"] = self.factory.create_event_publisher()
        return self._cache["event_publisher"]

    def get_outbox_repository(self, session: AsyncSession) -> Any:
        """Return an outbox repository for the given async DB session (not cached per session)."""
        if not self.factory:
            raise RuntimeError("Container not configured")
        return self.factory.create_outbox_repository(session)

    def get_event_store(self) -> Any:
        if "event_store" not in self._cache:
            if not self.factory:
                raise RuntimeError("Container not configured")
            self._cache["event_store"] = self.factory.create_event_store()
        return self._cache["event_store"]

    def get_file_storage(self) -> Any:
        if "file_storage" not in self._cache:
            if not self.factory:
                raise RuntimeError("Container not configured")
            self._cache["file_storage"] = self.factory.create_file_storage()
        return self._cache["file_storage"]

    def clear_cache(self) -> None:
        self._cache.clear()

    @classmethod
    def reset(cls) -> None:
        if cls._instance:
            cls._instance._cache.clear()
            cls._instance._initialized = False
        cls._instance = None

"""Version 1 API modules."""

from __future__ import annotations

__all__ = ["build_api_v1_router"]


def __getattr__(name: str):
    """Lazy import to avoid circular imports when loading route submodules in tests."""
    if name == "build_api_v1_router":
        from api.api.v1.router import build_api_v1_router

        return build_api_v1_router
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

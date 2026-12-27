"""
Configuration management for infrastructure layer.

Provides environment-based configuration using pydantic-settings.
"""

from infrastructure.config.settings import InfrastructureSettings

__all__ = ["InfrastructureSettings"]

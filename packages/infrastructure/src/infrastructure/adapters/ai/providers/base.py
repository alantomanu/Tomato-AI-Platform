"""
Base provider interface.
"""

from abc import ABC, abstractmethod
from typing import Any

from infrastructure.adapters.ai.types import AIResponse


class AIProviderBase(ABC):
    """Base class for AI provider implementations."""

    @abstractmethod
    async def generate_completion(
        self,
        prompt: str,
        system_message: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> AIResponse:
        """
        Generate completion from prompt.

        Args:
            prompt: User prompt
            system_message: Optional system message
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            **kwargs: Provider-specific parameters

        Returns:
            Standardized AIResponse
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is configured and available."""
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Get provider name."""
        pass

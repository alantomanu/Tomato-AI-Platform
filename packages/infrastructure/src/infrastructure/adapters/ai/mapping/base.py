"""
Base mapper for provider responses.
"""

from abc import ABC, abstractmethod
from typing import Any

from infrastructure.adapters.ai.types import AIResponse, TokenUsage


class ProviderMapper(ABC):
    """Base class for provider response mappers."""

    @abstractmethod
    def map_response(self, provider_response: Any) -> AIResponse:
        """
        Map provider-specific response to standardized AIResponse.

        Args:
            provider_response: Raw response from provider API

        Returns:
            Standardized AIResponse
        """
        pass

    @abstractmethod
    def extract_token_usage(self, provider_response: Any) -> TokenUsage:
        """
        Extract token usage from provider response.

        Args:
            provider_response: Raw response from provider API

        Returns:
            TokenUsage information
        """
        pass

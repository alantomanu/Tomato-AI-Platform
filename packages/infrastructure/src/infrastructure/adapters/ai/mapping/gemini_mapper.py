"""
Google Gemini response mapper.
"""

from datetime import datetime
from typing import Any

from infrastructure.adapters.ai.cost_tracking.calculator import CostCalculator
from infrastructure.adapters.ai.mapping.base import ProviderMapper
from infrastructure.adapters.ai.types import AIProvider, AIResponse, TokenUsage


class GeminiMapper(ProviderMapper):
    """Maps Google Gemini API responses to domain models."""

    def __init__(self, cost_calculator: CostCalculator) -> None:
        self.cost_calculator = cost_calculator

    def map_response(self, provider_response: Any) -> AIResponse:
        """Map Gemini GenerateContent response."""
        # Extract content
        content = provider_response.text if hasattr(provider_response, "text") else ""

        # Extract usage
        usage = self.extract_token_usage(provider_response)

        # Calculate cost
        cost = self.cost_calculator.calculate_cost(usage)

        # Extract model from provider response metadata
        model = getattr(provider_response, "model_name", "gemini-pro")

        return AIResponse(
            content=content,
            usage=usage,
            cost=cost,
            model=model,
            provider=AIProvider.GEMINI,
            metadata={
                "candidates": len(provider_response.candidates) if hasattr(provider_response, "candidates") else 1,
            },
        )

    def extract_token_usage(self, provider_response: Any) -> TokenUsage:
        """Extract token usage from Gemini response."""
        # Gemini provides usage metadata
        usage_metadata = getattr(provider_response, "usage_metadata", None)
        model = getattr(provider_response, "model_name", "gemini-pro")

        if usage_metadata:
            return TokenUsage(
                prompt_tokens=usage_metadata.prompt_token_count,
                completion_tokens=usage_metadata.candidates_token_count,
                total_tokens=usage_metadata.total_token_count,
                model=model,
                timestamp=datetime.now(),
            )

        # Fallback: estimate if usage not available
        return TokenUsage(
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            model=model,
            timestamp=datetime.now(),
        )

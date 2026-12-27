"""
OpenAI response mapper.
"""

from datetime import datetime
from typing import Any

from infrastructure.adapters.ai.cost_tracking.calculator import CostCalculator
from infrastructure.adapters.ai.mapping.base import ProviderMapper
from infrastructure.adapters.ai.types import AIProvider, AIResponse, TokenUsage


class OpenAIMapper(ProviderMapper):
    """Maps OpenAI API responses to domain models."""

    def __init__(self, cost_calculator: CostCalculator) -> None:
        self.cost_calculator = cost_calculator

    def map_response(self, provider_response: Any) -> AIResponse:
        """Map OpenAI ChatCompletion response."""
        # Extract content
        content = provider_response.choices[0].message.content or ""

        # Extract usage
        usage = self.extract_token_usage(provider_response)

        # Calculate cost
        cost = self.cost_calculator.calculate_cost(usage)

        return AIResponse(
            content=content,
            usage=usage,
            cost=cost,
            model=provider_response.model,
            provider=AIProvider.OPENAI,
            metadata={
                "finish_reason": provider_response.choices[0].finish_reason,
                "response_id": provider_response.id,
            },
        )

    def extract_token_usage(self, provider_response: Any) -> TokenUsage:
        """Extract token usage from OpenAI response."""
        usage_data = provider_response.usage

        return TokenUsage(
            prompt_tokens=usage_data.prompt_tokens,
            completion_tokens=usage_data.completion_tokens,
            total_tokens=usage_data.total_tokens,
            model=provider_response.model,
            timestamp=datetime.now(),
        )

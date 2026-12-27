"""
Cost calculation for AI usage.
"""

from datetime import datetime

from infrastructure.adapters.ai.cost_tracking.pricing import ModelPricing
from infrastructure.adapters.ai.types import CostMetrics, TokenUsage


class CostCalculator:
    """
    Calculate costs for AI token usage.

    Responsibilities:
    - Calculate per-request costs
    - Track cumulative costs
    - Support multiple models and providers
    """

    def __init__(self, pricing: ModelPricing | None = None) -> None:
        """
        Initialize cost calculator.

        Args:
            pricing: Optional custom pricing configuration
        """
        self.pricing = pricing or ModelPricing()
        self._cumulative_cost: float = 0.0

    def calculate_cost(self, usage: TokenUsage) -> CostMetrics:
        """
        Calculate cost for token usage.

        Args:
            usage: Token usage information

        Returns:
            Cost metrics with detailed breakdown
        """
        price = self.pricing.get_price(usage.model)

        if price is None:
            # Unknown model, return zero cost
            return CostMetrics(
                prompt_cost=0.0,
                completion_cost=0.0,
                total_cost=0.0,
                model=usage.model,
                timestamp=datetime.now(),
                usage=usage,
            )

        # Calculate costs (price is per 1K tokens)
        prompt_cost = (usage.prompt_tokens / 1000.0) * price.prompt_price_per_1k
        completion_cost = (usage.completion_tokens / 1000.0) * price.completion_price_per_1k
        total_cost = prompt_cost + completion_cost

        # Track cumulative cost
        self._cumulative_cost += total_cost

        return CostMetrics(
            prompt_cost=round(prompt_cost, 6),
            completion_cost=round(completion_cost, 6),
            total_cost=round(total_cost, 6),
            model=usage.model,
            timestamp=datetime.now(),
            usage=usage,
        )

    def get_cumulative_cost(self) -> float:
        """Get cumulative cost for the session."""
        return round(self._cumulative_cost, 6)

    def reset_cumulative_cost(self) -> None:
        """Reset cumulative cost tracking."""
        self._cumulative_cost = 0.0

    @staticmethod
    def estimate_cost(model: str, estimated_tokens: int, pricing: ModelPricing | None = None) -> float:
        """
        Estimate cost for a given number of tokens.

        Args:
            model: Model identifier
            estimated_tokens: Estimated total tokens
            pricing: Optional custom pricing

        Returns:
            Estimated cost in USD
        """
        pricing = pricing or ModelPricing()
        price = pricing.get_price(model)

        if price is None:
            return 0.0

        # Assume 70% prompt, 30% completion as rough estimate
        prompt_tokens = int(estimated_tokens * 0.7)
        completion_tokens = int(estimated_tokens * 0.3)

        prompt_cost = (prompt_tokens / 1000.0) * price.prompt_price_per_1k
        completion_cost = (completion_tokens / 1000.0) * price.completion_price_per_1k

        return round(prompt_cost + completion_cost, 6)

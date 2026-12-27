"""
Tests for cost tracking.
"""

from datetime import datetime

from infrastructure.adapters.ai.cost_tracking.calculator import CostCalculator
from infrastructure.adapters.ai.cost_tracking.pricing import ModelPricing
from infrastructure.adapters.ai.types import AIModel, TokenUsage


class TestModelPricing:
    """Test model pricing."""

    def test_get_price_for_known_model(self) -> None:
        """Test getting price for known model."""
        price = ModelPricing.get_price(AIModel.GPT_4.value)

        assert price is not None
        assert price.prompt_price_per_1k > 0
        assert price.completion_price_per_1k > 0

    def test_get_price_for_unknown_model(self) -> None:
        """Test getting price for unknown model."""
        price = ModelPricing.get_price("unknown-model")

        assert price is None

    def test_add_custom_pricing(self) -> None:
        """Test adding custom pricing."""
        ModelPricing.add_custom_pricing("custom-model", 0.001, 0.002)
        price = ModelPricing.get_price("custom-model")

        assert price is not None
        assert price.prompt_price_per_1k == 0.001
        assert price.completion_price_per_1k == 0.002


class TestCostCalculator:
    """Test cost calculator."""

    def test_calculate_cost(self) -> None:
        """Test cost calculation."""
        calculator = CostCalculator()
        usage = TokenUsage(
            prompt_tokens=1000,
            completion_tokens=500,
            total_tokens=1500,
            model=AIModel.GPT_4.value,
            timestamp=datetime.now(),
        )

        cost = calculator.calculate_cost(usage)

        assert cost.prompt_cost > 0
        assert cost.completion_cost > 0
        assert cost.total_cost == cost.prompt_cost + cost.completion_cost

    def test_calculate_cost_unknown_model(self) -> None:
        """Test cost calculation for unknown model."""
        calculator = CostCalculator()
        usage = TokenUsage(
            prompt_tokens=1000,
            completion_tokens=500,
            total_tokens=1500,
            model="unknown-model",
            timestamp=datetime.now(),
        )

        cost = calculator.calculate_cost(usage)

        assert cost.total_cost == 0.0

    def test_cumulative_cost_tracking(self) -> None:
        """Test cumulative cost tracking."""
        calculator = CostCalculator()

        usage1 = TokenUsage(
            prompt_tokens=1000,
            completion_tokens=500,
            total_tokens=1500,
            model=AIModel.GPT_4.value,
            timestamp=datetime.now(),
        )
        usage2 = TokenUsage(
            prompt_tokens=2000,
            completion_tokens=1000,
            total_tokens=3000,
            model=AIModel.GPT_4.value,
            timestamp=datetime.now(),
        )

        cost1 = calculator.calculate_cost(usage1)
        cost2 = calculator.calculate_cost(usage2)

        cumulative = calculator.get_cumulative_cost()

        assert cumulative == cost1.total_cost + cost2.total_cost

    def test_estimate_cost(self) -> None:
        """Test cost estimation."""
        estimated = CostCalculator.estimate_cost(AIModel.GPT_4.value, 1000)

        assert estimated > 0

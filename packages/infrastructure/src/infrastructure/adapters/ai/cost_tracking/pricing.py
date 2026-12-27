"""
Model pricing configurations.
"""

from dataclasses import dataclass

from infrastructure.adapters.ai.types import AIModel


@dataclass
class ModelPrice:
    """Pricing for an AI model."""

    prompt_price_per_1k: float  # USD per 1K tokens
    completion_price_per_1k: float  # USD per 1K tokens
    model: str


def _pricing_key_as_str(key: AIModel | str) -> str:
    """Normalize PRICING dict keys (enum members or custom model id strings)."""
    return key.value if isinstance(key, AIModel) else str(key)


class ModelPricing:
    """
    Model pricing information.

    Prices are in USD per 1,000 tokens.
    These are approximate prices as of 2024 and should be updated regularly.
    """

    # OpenAI Pricing (approximate)
    PRICING: dict[AIModel | str, ModelPrice] = {
        AIModel.GPT_4_TURBO: ModelPrice(
            prompt_price_per_1k=0.01,
            completion_price_per_1k=0.03,
            model=AIModel.GPT_4_TURBO.value,
        ),
        AIModel.GPT_4: ModelPrice(
            prompt_price_per_1k=0.03,
            completion_price_per_1k=0.06,
            model=AIModel.GPT_4.value,
        ),
        AIModel.GPT_35_TURBO: ModelPrice(
            prompt_price_per_1k=0.0005,
            completion_price_per_1k=0.0015,
            model=AIModel.GPT_35_TURBO.value,
        ),
        # Google Gemini Pricing (approximate)
        AIModel.GEMINI_PRO: ModelPrice(
            prompt_price_per_1k=0.00025,
            completion_price_per_1k=0.0005,
            model=AIModel.GEMINI_PRO.value,
        ),
        AIModel.GEMINI_PRO_VISION: ModelPrice(
            prompt_price_per_1k=0.00025,
            completion_price_per_1k=0.0005,
            model=AIModel.GEMINI_PRO_VISION.value,
        ),
    }

    @classmethod
    def get_price(cls, model: str) -> ModelPrice | None:
        """
        Get pricing for a model.

        Args:
            model: Model identifier

        Returns:
            ModelPrice if found, None otherwise
        """
        # Try exact match first
        for ai_model, price in cls.PRICING.items():
            if _pricing_key_as_str(ai_model) == model:
                return price

        # Try fuzzy match (e.g., dated snapshots vs catalog names like "gpt-4o")
        for ai_model, price in cls.PRICING.items():
            if model.startswith(_pricing_key_as_str(ai_model).split("-")[0]):
                return price

        return None

    @classmethod
    def add_custom_pricing(cls, model: str, prompt_price: float, completion_price: float) -> None:
        """
        Add custom pricing for a model.

        Args:
            model: Model identifier
            prompt_price: Price per 1K prompt tokens
            completion_price: Price per 1K completion tokens
        """
        # Create a custom key for non-enum models
        cls.PRICING[model] = ModelPrice(  # type: ignore
            prompt_price_per_1k=prompt_price,
            completion_price_per_1k=completion_price,
            model=model,
        )

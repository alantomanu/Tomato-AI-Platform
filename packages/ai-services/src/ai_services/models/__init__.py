"""Provider-agnostic request/response models for AI interactions."""

from dataclasses import dataclass


@dataclass
class PromptRequest:
    """Generic prompt request for text generation."""

    prompt: str
    context: str | None = None
    max_tokens: int | None = None
    temperature: float | None = 0.7


@dataclass
class PromptResponse:
    """Generic prompt response from text generation."""

    text: str
    model_used: str
    tokens_used: int
    finish_reason: str


__all__ = [
    "PromptRequest",
    "PromptResponse",
]

"""
Type definitions for AI adapters.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class AIProvider(StrEnum):
    """Supported AI providers."""

    OPENAI = "openai"
    GEMINI = "gemini"


class AIModel(StrEnum):
    """Supported AI models."""

    # OpenAI models
    GPT_4_TURBO = "gpt-4o"
    GPT_4 = "gpt-4"
    GPT_35_TURBO = "gpt-3.5-turbo"

    # Google Gemini models
    GEMINI_PRO = "gemini-pro"
    GEMINI_PRO_VISION = "gemini-pro-vision"


@dataclass
class TokenUsage:
    """Token usage information."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model: str
    timestamp: datetime


@dataclass
class CostMetrics:
    """Cost tracking metrics."""

    prompt_cost: float
    completion_cost: float
    total_cost: float
    model: str
    timestamp: datetime
    usage: TokenUsage


@dataclass
class GuardrailViolation:
    """Represents a guardrail violation."""

    type: str
    severity: str  # "low", "medium", "high", "critical"
    message: str
    field: str | None = None
    details: dict[str, Any] | None = None


@dataclass
class GuardrailResult:
    """Result of guardrail checks."""

    passed: bool
    violations: list[GuardrailViolation]
    sanitized_input: str | None = None


@dataclass
class AIResponse:
    """Standardized AI response with metadata."""

    content: str
    usage: TokenUsage
    cost: CostMetrics
    model: str
    provider: AIProvider
    metadata: dict[str, Any] | None = None

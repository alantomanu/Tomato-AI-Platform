"""
Provider-agnostic AI capability interfaces.

No curriculum or teaching-specific contracts — only generic LLM text generation
and facial recognition (identity) gateways.
"""

from typing import Protocol

from ai_services.interfaces.facial_recognition import (
    AntiSpoofResult,
    FacialEnrollmentRequest,
    FacialEnrollmentResult,
    FacialIdentificationResult,
    FacialRecognitionService,
    FacialVerificationRequest,
    FacialVerificationResult,
    LivenessDetectionResult,
)
from ai_services.models import PromptRequest, PromptResponse


class LLMService(Protocol):
    """Base interface for text generation (any compliant LLM provider)."""

    async def generate_text(
        self,
        request: PromptRequest,
    ) -> PromptResponse:
        ...


__all__ = [
    "LLMService",
    "FacialRecognitionService",
    "FacialEnrollmentRequest",
    "FacialEnrollmentResult",
    "FacialVerificationRequest",
    "FacialVerificationResult",
    "FacialIdentificationResult",
    "LivenessDetectionResult",
    "AntiSpoofResult",
]

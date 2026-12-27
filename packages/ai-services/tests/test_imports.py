"""Smoke tests for package exports."""

from ai_services import (
    AntiSpoofResult,
    FacialRecognitionService,
    LLMService,
    PromptRequest,
    PromptResponse,
)


def test_core_exports_exist() -> None:
    assert LLMService is not None
    assert FacialRecognitionService is not None
    assert PromptRequest is not None
    assert PromptResponse is not None
    assert AntiSpoofResult is not None

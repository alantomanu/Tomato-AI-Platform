"""Common API schemas used across multiple endpoints."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Standard error response schema."""

    error_code: str = Field(
        ...,
        description="Machine-readable error code",
        examples=["RESOURCE_NOT_FOUND", "VALIDATION_FAILED"],
    )
    detail: str = Field(..., description="Human-readable error message")
    context: dict[str, Any] | None = Field(
        None, description="Additional context about the error"
    )


class MessageResponse(BaseModel):
    """Simple message response schema."""

    message: str = Field(..., description="Response message")
    data: dict[str, Any] | None = Field(None, description="Optional response data")

"""Chat completion request invariants for the Tomato gateway."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from domain.tomato.errors import TomatoValidationError

_ALLOWED_ROLES = frozenset({"system", "user", "assistant", "tool"})
_MAX_MESSAGES = 128
_MAX_CONTENT_CHARS = 32_000


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] | None = None


@dataclass(frozen=True)
class ChatRequest:
    model: str
    messages: list[ChatMessage]
    stream: bool = False
    tools: list[dict[str, Any]] = field(default_factory=list)
    tool_choice: str | dict[str, Any] | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    response_format: dict[str, Any] | None = None
    prompt_slug: str | None = None
    prompt_variables: dict[str, Any] = field(default_factory=dict)


def validate_chat_request(request: ChatRequest) -> None:
    """Reject malformed chat requests before routing or provider I/O."""
    if not request.model or not request.model.strip():
        raise TomatoValidationError("model is required", code="invalid_model")
    if not request.messages:
        raise TomatoValidationError("messages must not be empty", code="empty_messages")
    if len(request.messages) > _MAX_MESSAGES:
        raise TomatoValidationError("too many messages", code="too_many_messages")
    for index, message in enumerate(request.messages):
        if message.role not in _ALLOWED_ROLES:
            raise TomatoValidationError(
                f"unsupported role at index {index}",
                code="invalid_role",
            )
        content = message.content or ""
        if len(content) > _MAX_CONTENT_CHARS:
            raise TomatoValidationError("message content is too large", code="message_too_large")
        if message.role == "tool" and not message.tool_call_id:
            raise TomatoValidationError("tool messages require tool_call_id", code="missing_tool_call_id")
    if request.tools and any(not isinstance(tool, dict) for tool in request.tools):
        raise TomatoValidationError("tools must be objects", code="invalid_tools")

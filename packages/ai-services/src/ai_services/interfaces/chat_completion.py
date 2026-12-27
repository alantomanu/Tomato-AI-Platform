"""Normalized chat-completion gateway contracts used by Tomato adapters."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class NormalizedChatResult:
    content: str | None
    finish_reason: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None


class ChatCompletionProvider(Protocol):
    slug: str

    async def complete(
        self, *, model: str, payload: dict[str, Any], timeout_seconds: float
    ) -> NormalizedChatResult: ...

    def stream(
        self, *, model: str, payload: dict[str, Any], timeout_seconds: float
    ) -> AsyncIterator[dict[str, Any]]: ...

    async def ping(self, timeout_seconds: float) -> bool: ...

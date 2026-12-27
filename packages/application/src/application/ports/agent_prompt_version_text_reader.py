"""Read operator-facing agent prompt text for a versioned row (admin playground)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID


class AgentPromptVersionTextReader(Protocol):
    async def load_prompt_text_for_version(self, *, version_id: UUID) -> str | None:
        """Return ``prompt_text`` for the row, or ``None`` if missing."""

    async def load_default_published_prompt_text(self, *, agent_id: str) -> str | None:
        """Return the published default ``prompt_text`` for ``agent_id``, or ``None``."""

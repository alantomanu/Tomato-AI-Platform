"""Playground pageContext helpers for governed SkillVersion testing."""

from __future__ import annotations

from typing import Any


def skill_version_override_from_page_context(ctx: dict[str, Any] | None) -> int | None:
    if not ctx:
        return None
    for key in ("skillVersion", "skill_version", "draftSkillVersion"):
        raw = ctx.get(key)
        if raw is None or raw == "":
            continue
        try:
            return int(raw)
        except (TypeError, ValueError):
            continue
    return None


def allow_draft_skill_contract_from_page_context(ctx: dict[str, Any] | None) -> bool:
    if not ctx or str(ctx.get("mode") or "") != "playground":
        return False
    if not bool(ctx.get("useDraftSkillContract") or ctx.get("use_draft_skill_contract")):
        return False
    return skill_version_override_from_page_context(ctx) is not None


def playground_governed_runtime_options(
    page_ctx: dict[str, Any] | None,
) -> tuple[int | None, bool]:
    ctx = page_ctx or {}
    version_override = skill_version_override_from_page_context(ctx)
    allow_draft = allow_draft_skill_contract_from_page_context(ctx)
    return version_override, allow_draft


__all__ = [
    "allow_draft_skill_contract_from_page_context",
    "playground_governed_runtime_options",
    "skill_version_override_from_page_context",
]

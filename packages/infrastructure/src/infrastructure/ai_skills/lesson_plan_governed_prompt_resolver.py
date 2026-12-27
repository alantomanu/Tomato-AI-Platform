"""Resolve governed contract policy + agent prompt versions for lesson plan generation."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from application.ports.agent_prompt_version_text_reader import AgentPromptVersionTextReader
from application.use_cases.commands.agent_governance.build_governed_runtime_instructions import (
    BuildGovernedRuntimeInstructionsUseCase,
    GovernedRuntimeCompiled,
    GovernedRuntimeFallback,
)

from infrastructure.adapters.agent_prompt_version_seeds import skill_id_for_agent
from infrastructure.ai_skills.playground_governed_skill_context import (
    playground_governed_runtime_options,
)

logger = logging.getLogger(__name__)

LESSON_PLAN_GENERATOR_AGENT_ID = "lesson-plan-generator"
LESSON_PLAN_GENERATOR_SKILL_ID = (
    skill_id_for_agent(LESSON_PLAN_GENERATOR_AGENT_ID) or "lesson_plan_generator"
)


@dataclass(frozen=True, slots=True)
class LessonPlanGovernedPromptLayers:
    """Prompt supplements merged into lesson plan generator system prompts."""

    agent_prompt_supplement: str
    governed_policy_supplement: str
    governed_used: bool
    governed_fallback_reason: str | None
    skill_version: int | None
    prompt_hash_prefix: str | None


class LessonPlanGovernedPromptResolver:
    """Loads operator-tuned agent prompts and governed SkillVersion policy."""

    def __init__(
        self,
        *,
        agent_prompt_reader: AgentPromptVersionTextReader,
        governed_runtime: BuildGovernedRuntimeInstructionsUseCase,
    ) -> None:
        self._agent_prompt_reader = agent_prompt_reader
        self._governed_runtime = governed_runtime

    async def resolve_layers(
        self,
        *,
        page_ctx: dict[str, Any] | None = None,
        governed_payload: dict[str, Any] | None = None,
        use_production_default_prompt: bool = False,
    ) -> LessonPlanGovernedPromptLayers:
        ctx = page_ctx or {}
        version_override, allow_draft = playground_governed_runtime_options(ctx)

        agent_supplement = await self._load_agent_prompt_supplement(
            page_ctx=ctx,
            use_production_default=use_production_default_prompt,
        )
        governed_supplement = ""
        governed_used = False
        fallback_reason: str | None = None
        skill_version: int | None = None
        prompt_hash_prefix: str | None = None

        decision = await self._governed_runtime.execute(
            skill_id=LESSON_PLAN_GENERATOR_SKILL_ID,
            payload=governed_payload,
            prompt_profile="lesson_plan_batch",
            version_override=version_override,
            allow_draft_contract=allow_draft,
        )
        if isinstance(decision, GovernedRuntimeCompiled):
            governed_supplement = decision.instructions.strip()
            governed_used = bool(governed_supplement)
            skill_version = decision.skill_version
            if decision.prompt_hash:
                prompt_hash_prefix = decision.prompt_hash[:12]
        elif isinstance(decision, GovernedRuntimeFallback):
            fallback_reason = decision.reason
            skill_version = decision.skill_version
            logger.warning(
                "lesson_plan_governed_runtime_fallback",
                extra={
                    "skill_id": LESSON_PLAN_GENERATOR_SKILL_ID,
                    "reason": fallback_reason,
                    "skill_version": skill_version,
                    "version_override": version_override,
                },
            )

        return LessonPlanGovernedPromptLayers(
            agent_prompt_supplement=agent_supplement,
            governed_policy_supplement=governed_supplement,
            governed_used=governed_used,
            governed_fallback_reason=fallback_reason,
            skill_version=skill_version,
            prompt_hash_prefix=prompt_hash_prefix,
        )

    async def _load_agent_prompt_supplement(
        self,
        *,
        page_ctx: dict[str, Any],
        use_production_default: bool,
    ) -> str:
        text: str | None = None
        vid_raw = page_ctx.get("agentPromptVersionId") or page_ctx.get("agent_prompt_version_id")
        if vid_raw:
            try:
                vid = uuid.UUID(str(vid_raw))
            except (TypeError, ValueError):
                vid = None
            if vid is not None:
                text = await self._agent_prompt_reader.load_prompt_text_for_version(
                    version_id=vid
                )
        elif use_production_default:
            text = await self._agent_prompt_reader.load_default_published_prompt_text(
                agent_id=LESSON_PLAN_GENERATOR_AGENT_ID
            )
        if not (text or "").strip():
            return ""
        return (
            "\n\n---\nOPERATOR AGENT PROMPT VERSION "
            "(authoring policy; keep JSON output contract):\n"
            f"{text.strip()}\n"
        )


def format_template_structure_supremacy_block(
    template_section_titles: tuple[str, ...],
) -> str:
    """Optional template heading supremacy block when curriculum templates exist."""
    if not template_section_titles:
        return ""
    headings = "\n".join(f"- {title}" for title in template_section_titles)
    return (
        "\n\n---\nSELECTED LESSON PLAN TEMPLATE STRUCTURE (binding `##` headings):\n"
        f"{headings}\n"
    )


def merge_lesson_plan_generator_system_prompt(
    base_system: str,
    layers: LessonPlanGovernedPromptLayers,
    *,
    template_section_titles: tuple[str, ...] = (),
) -> str:
    """Append governed policy and operator prompt supplements to the base system prompt."""
    parts = [base_system.strip()]
    if layers.governed_policy_supplement.strip():
        parts.append(
            "\n\n---\nGOVERNED OUTPUT SPECIFICATION "
            f"(SkillVersion v{layers.skill_version or '?'}; binding for markdown structure, "
            "pedagogy, and quality bar):\n"
            f"{layers.governed_policy_supplement.strip()}"
        )
    if layers.agent_prompt_supplement.strip():
        parts.append(layers.agent_prompt_supplement.strip())
    supremacy = format_template_structure_supremacy_block(template_section_titles)
    if supremacy.strip():
        parts.append(supremacy.rstrip())
    return "\n".join(parts).strip() + "\n"


__all__ = [
    "LESSON_PLAN_GENERATOR_AGENT_ID",
    "LESSON_PLAN_GENERATOR_SKILL_ID",
    "LessonPlanGovernedPromptLayers",
    "LessonPlanGovernedPromptResolver",
    "merge_lesson_plan_generator_system_prompt",
]

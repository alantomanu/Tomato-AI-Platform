"""Lesson plan governed prompt layering."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

import pytest
from application.use_cases.commands.agent_governance.build_governed_runtime_instructions import (
    GovernedRuntimeCompiled,
    GovernedRuntimeFallback,
)
from domain.agent_governance import RuntimeMode

from infrastructure.ai_skills.lesson_plan_governed_prompt_resolver import (
    LessonPlanGovernedPromptResolver,
    merge_lesson_plan_generator_system_prompt,
)


@pytest.mark.asyncio
async def test_resolve_layers_merges_governed_and_default_agent_prompt() -> None:
    governed = AsyncMock()
    governed.execute = AsyncMock(
        return_value=GovernedRuntimeCompiled(
            instructions="Policy: time-bounded session plans.",
            instruction_template_ref="lesson_plan_generator/governed-v0",
            prompt_hash="b" * 64,
            skill_version=0,
            runtime_mode=RuntimeMode.GOVERNED_RUNTIME,
        )
    )
    reader = AsyncMock()
    reader.load_default_published_prompt_text = AsyncMock(
        return_value="Prefer worked numerical examples."
    )
    resolver = LessonPlanGovernedPromptResolver(
        agent_prompt_reader=reader,
        governed_runtime=governed,
    )
    layers = await resolver.resolve_layers(
        governed_payload={"sessionCount": 12},
        use_production_default_prompt=True,
    )
    assert layers.governed_used is True
    assert "time-bounded" in layers.governed_policy_supplement
    assert "worked numerical" in layers.agent_prompt_supplement
    merged = merge_lesson_plan_generator_system_prompt("BASE", layers)
    assert merged.startswith("BASE")
    assert "GOVERNED OUTPUT SPECIFICATION" in merged


@pytest.mark.asyncio
async def test_resolve_layers_playground_uses_version_override() -> None:
    governed = AsyncMock()
    governed.execute = AsyncMock(
        return_value=GovernedRuntimeCompiled(
            instructions="Draft policy.",
            instruction_template_ref="lesson_plan_generator/governed-v2",
            prompt_hash="c" * 64,
            skill_version=2,
            runtime_mode=RuntimeMode.GOVERNED_RUNTIME,
        )
    )
    reader = AsyncMock()
    reader.load_prompt_text_for_version = AsyncMock(return_value="Playground prompt.")
    resolver = LessonPlanGovernedPromptResolver(
        agent_prompt_reader=reader,
        governed_runtime=governed,
    )
    prompt_vid = str(uuid.uuid4())
    layers = await resolver.resolve_layers(
        page_ctx={
            "mode": "playground",
            "skillVersion": 2,
            "useDraftSkillContract": True,
            "agentPromptVersionId": prompt_vid,
        },
        use_production_default_prompt=False,
    )
    assert layers.skill_version == 2
    governed.execute.assert_awaited_once()
    call_kwargs = governed.execute.await_args.kwargs
    assert call_kwargs["version_override"] == 2
    assert call_kwargs["allow_draft_contract"] is True


@pytest.mark.asyncio
async def test_resolve_layers_production_fails_without_governed_policy() -> None:
    governed = AsyncMock()
    governed.execute = AsyncMock(
        return_value=GovernedRuntimeFallback(
            reason="readiness_blocked",
            skill_version=0,
            readiness_status="blocked",
        )
    )
    reader = AsyncMock()
    reader.load_default_published_prompt_text = AsyncMock(return_value=None)
    resolver = LessonPlanGovernedPromptResolver(
        agent_prompt_reader=reader,
        governed_runtime=governed,
    )
    layers = await resolver.resolve_layers(use_production_default_prompt=True)
    assert layers.governed_used is False
    assert layers.governed_fallback_reason == "readiness_blocked"

"""Map admin skill agent registry ids to governance skill ids."""

from __future__ import annotations

_AGENT_TO_SKILL: dict[str, str] = {
    "lesson-plan-generator": "lesson_plan_generator",
}


def skill_id_for_agent(agent_id: str) -> str | None:
    return _AGENT_TO_SKILL.get(agent_id)

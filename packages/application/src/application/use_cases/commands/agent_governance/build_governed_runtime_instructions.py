"""Governed runtime instruction DTOs (Phase 8 surface — boilerplate foundation)."""

from __future__ import annotations

from dataclasses import dataclass

from domain.agent_governance import RuntimeMode


@dataclass(frozen=True, slots=True)
class GovernedRuntimeCompiled:
    """A successful compile + render of governed instructions."""

    instructions: str
    instruction_template_ref: str
    prompt_hash: str
    skill_version: int
    runtime_mode: RuntimeMode
    readiness_status: str = "ready_for_preview"


@dataclass(frozen=True, slots=True)
class GovernedRuntimeFallback:
    """Fallback to legacy with a documented reason."""

    reason: str
    skill_version: int | None = None
    readiness_status: str | None = None


GovernedRuntimeDecision = GovernedRuntimeCompiled | GovernedRuntimeFallback

FALLBACK_REASON_FEATURE_FLAG_DISABLED = "feature_flag_disabled"
FALLBACK_REASON_SKILL_UNKNOWN = "skill_unknown"
FALLBACK_REASON_NO_ACTIVE_VERSION = "no_active_version"
FALLBACK_REASON_READINESS_NOT_READY_PREFIX = "readiness_"
FALLBACK_REASON_CONTRACT_FETCH_FAILED = "contract_fetch_failed"
FALLBACK_REASON_COMPILE_FAILED = "compile_failed"
FALLBACK_REASON_EMPTY_INSTRUCTIONS = "empty_instructions"
FALLBACK_REASON_INTERNAL_ERROR = "internal_error"


class BuildGovernedRuntimeInstructionsUseCase:
    """Read-only orchestrator — full implementation ships with governance migrations."""

    async def execute(self, **_kwargs: object) -> GovernedRuntimeDecision:
        raise NotImplementedError(
            "Governed runtime compilation requires agent governance migrations "
            "(see docs/architecture/AGENT-SKILL-FOUNDATION.md)."
        )


__all__ = [
    "BuildGovernedRuntimeInstructionsUseCase",
    "FALLBACK_REASON_COMPILE_FAILED",
    "FALLBACK_REASON_CONTRACT_FETCH_FAILED",
    "FALLBACK_REASON_EMPTY_INSTRUCTIONS",
    "FALLBACK_REASON_FEATURE_FLAG_DISABLED",
    "FALLBACK_REASON_INTERNAL_ERROR",
    "FALLBACK_REASON_NO_ACTIVE_VERSION",
    "FALLBACK_REASON_READINESS_NOT_READY_PREFIX",
    "FALLBACK_REASON_SKILL_UNKNOWN",
    "GovernedRuntimeCompiled",
    "GovernedRuntimeDecision",
    "GovernedRuntimeFallback",
]

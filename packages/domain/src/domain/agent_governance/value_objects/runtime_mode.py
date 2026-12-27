"""Conceptual runtime mode for a governed agent run."""

from __future__ import annotations

from enum import StrEnum


class RuntimeMode(StrEnum):
    """Adoption stage for a skill-based agent in the governance lifecycle."""

    LEGACY_RUNTIME = "legacy_runtime"
    GOVERNED_RUNTIME = "governed_runtime"
    EVALUATION_ONLY = "evaluation_only"
    MENTOR_READY = "mentor_ready"

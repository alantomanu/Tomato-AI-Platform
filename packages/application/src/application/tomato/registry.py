"""Prompt registry and eval-run orchestration."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from domain.tomato.errors import TomatoValidationError

from application.tomato.ports import EvalJobRepository, PromptRepository, TraceQueue


class PromptRegistry:
    def __init__(self, prompts: PromptRepository) -> None:
        self._prompts = prompts

    async def list_prompts(self, team_id: UUID | None = None) -> dict[str, Any]:
        return {"prompts": await self._prompts.list_prompts(team_id)}

    async def create_prompt(
        self, *, team_id: UUID, name: str, slug: str, description: str | None
    ) -> dict[str, Any]:
        if not name.strip() or not slug.strip():
            raise TomatoValidationError("name and slug are required", code="invalid_prompt")
        return await self._prompts.create_prompt(
            team_id=team_id, name=name.strip(), slug=slug.strip(), description=description
        )

    async def add_version(
        self,
        *,
        prompt_id: UUID,
        system_prompt: str | None,
        user_template: str | None,
        variables: dict[str, Any] | None,
    ) -> dict[str, Any]:
        return await self._prompts.add_version(
            prompt_id=prompt_id,
            system_prompt=system_prompt,
            user_template=user_template,
            variables=variables or {},
        )

    async def promote(self, prompt_id: UUID, version_id: UUID) -> dict[str, Any]:
        try:
            return await self._prompts.promote_version(prompt_id, version_id)
        except ValueError as exc:
            raise TomatoValidationError("prompt version not found", code="not_found") from exc


class EvalControl:
    def __init__(self, evals: EvalJobRepository, queue: TraceQueue) -> None:
        self._evals = evals
        self._queue = queue

    async def create_dataset(
        self, *, team_id: UUID, name: str, description: str | None, cases: list[dict[str, Any]]
    ) -> dict[str, Any]:
        if not cases:
            raise TomatoValidationError("eval dataset needs at least one case", code="empty_dataset")
        return await self._evals.create_dataset(
            team_id=team_id, name=name, description=description, cases=cases
        )

    async def list_datasets(self, team_id: UUID | None = None) -> dict[str, Any]:
        return {"datasets": await self._evals.list_datasets(team_id)}

    async def start_run(
        self,
        *,
        team_id: UUID,
        dataset_id: UUID,
        name: str,
        prompt_version_ids: list[str],
        model_names: list[str],
    ) -> dict[str, Any]:
        if len(prompt_version_ids) < 2:
            raise TomatoValidationError("compare at least two prompt versions", code="invalid_eval")
        if len(model_names) < 2:
            raise TomatoValidationError("compare at least two models", code="invalid_eval")
        run = await self._evals.create_run(
            team_id=team_id,
            dataset_id=dataset_id,
            name=name,
            configuration={
                "prompt_version_ids": prompt_version_ids,
                "model_names": model_names,
            },
        )
        await self._queue.publish(
            {"event_id": str(uuid4()), "run_id": run["id"], "team_id": str(team_id)},
            1.0,
        )
        return run

    async def get_run(self, run_id: UUID) -> dict[str, Any]:
        run = await self._evals.get_run(run_id)
        if run is None:
            raise TomatoValidationError("eval run not found", code="not_found")
        return run

    async def list_runs(self, team_id: UUID | None = None) -> dict[str, Any]:
        return {"runs": await self._evals.list_runs(team_id)}

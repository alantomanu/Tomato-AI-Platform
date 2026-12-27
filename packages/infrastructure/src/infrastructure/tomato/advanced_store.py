"""SQLAlchemy stores for guardrails, cache, prompts, evals, and shadow reports."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from application.tomato.ports import CachedCompletion, GuardrailPolicy, ResolvedPrompt
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.tomato_models import (
    EMBEDDING_MODEL_NAME,
    BlockedTopic,
    EvalCase,
    EvalDataset,
    EvalResult,
    EvalRun,
    Prompt,
    PromptVersion,
    ProviderModel,
    RequestTrace,
    SemanticCacheEntry,
    ShadowComparison,
    TeamGuardrail,
)


class SqlAlchemyGuardrailRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_policy(self, team_id: UUID) -> GuardrailPolicy:
        row = await self._session.scalar(select(TeamGuardrail).where(TeamGuardrail.team_id == team_id))
        topics = (
            await self._session.scalars(
                select(BlockedTopic.topic).where(
                    BlockedTopic.team_id == team_id, BlockedTopic.status == "active"
                )
            )
        ).all()
        configured = []
        config = row.configuration if row is not None else {}
        if isinstance(config, dict):
            configured = [str(item) for item in (config.get("blocked_topics") or []) if str(item).strip()]
        merged = tuple(dict.fromkeys([*configured, *[str(item) for item in topics]]))
        cache_cfg = config.get("cache") if isinstance(config, dict) else {}
        shadow_cfg = config.get("shadow") if isinstance(config, dict) else {}
        if not isinstance(cache_cfg, dict):
            cache_cfg = {}
        if not isinstance(shadow_cfg, dict):
            shadow_cfg = {}
        return GuardrailPolicy(
            pii_enabled=True if row is None else bool(row.is_pii_redaction_enabled),
            phone=True if row is None else bool(row.is_phone_redaction_enabled),
            email=True if row is None else bool(row.is_email_redaction_enabled),
            aadhaar=True if row is None else bool(row.is_aadhaar_redaction_enabled),
            pan=True if row is None else bool(row.is_pan_redaction_enabled),
            blocked_topics_enabled=bool(merged) if row is None else bool(row.is_blocked_topics_enabled or merged),
            blocked_topics=merged,
            json_validation_enabled=True if row is None else bool(row.is_json_validation_enabled or True),
            repair_retry_enabled=True if row is None else bool(row.is_repair_retry_enabled or True),
            cache_enabled=bool(cache_cfg.get("enabled", True)),
            cache_ttl_seconds=int(cache_cfg.get("ttl_seconds") or 300),
            cache_similarity_threshold=float(cache_cfg.get("similarity_threshold") or 0.92),
            shadow_enabled=bool(shadow_cfg.get("enabled", False)),
            shadow_model=str(shadow_cfg["model"]) if shadow_cfg.get("model") else None,
        )

    async def upsert_policy(self, team_id: UUID, policy: GuardrailPolicy) -> GuardrailPolicy:
        row = await self._session.scalar(select(TeamGuardrail).where(TeamGuardrail.team_id == team_id))
        if row is None:
            row = TeamGuardrail(id=uuid4(), team_id=team_id)
            self._session.add(row)
        row.is_pii_redaction_enabled = policy.pii_enabled
        row.is_phone_redaction_enabled = policy.phone
        row.is_email_redaction_enabled = policy.email
        row.is_aadhaar_redaction_enabled = policy.aadhaar
        row.is_pan_redaction_enabled = policy.pan
        row.is_blocked_topics_enabled = policy.blocked_topics_enabled
        row.is_json_validation_enabled = policy.json_validation_enabled
        row.is_repair_retry_enabled = policy.repair_retry_enabled
        row.configuration = {
            **(row.configuration or {}),
            "blocked_topics": list(policy.blocked_topics),
            "cache": {
                "enabled": policy.cache_enabled,
                "ttl_seconds": policy.cache_ttl_seconds,
                "similarity_threshold": policy.cache_similarity_threshold,
            },
            "shadow": {"enabled": policy.shadow_enabled, "model": policy.shadow_model},
        }
        existing = (
            await self._session.scalars(select(BlockedTopic).where(BlockedTopic.team_id == team_id))
        ).all()
        for item in existing:
            item.status = "inactive"
        for topic in policy.blocked_topics:
            self._session.add(
                BlockedTopic(
                    id=uuid4(),
                    team_id=team_id,
                    topic=topic,
                    rule_type="keyword",
                    status="active",
                )
            )
        await self._session.flush()
        return await self.get_policy(team_id)


class SqlAlchemySemanticCacheStore:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lookup(
        self,
        *,
        team_id: UUID,
        cache_key: str,
        embedding: list[float],
        threshold: float,
        prompt_version_id: UUID | None,
        requested_model: str,
        response_format_digest: str,
    ) -> CachedCompletion | None:
        exact = await self._session.scalar(
            select(SemanticCacheEntry).where(
                SemanticCacheEntry.team_id == team_id,
                SemanticCacheEntry.cache_key == cache_key,
                SemanticCacheEntry.expires_at > datetime.now(UTC),
            )
        )
        if exact is not None and _prompt_version_matches(exact.prompt_version_id, prompt_version_id):
            exact.hit_count += 1
            await self._session.flush()
            return CachedCompletion(exact.response_payload, 1.0, exact.id)
        vector = "[" + ",".join(repr(float(item)) for item in embedding) + "]"
        result = await self._session.execute(
            text(
                """
                SELECT id, response_payload, prompt_version_id,
                       1 - (embedding <=> CAST(:embedding AS vector)) AS similarity
                FROM semantic_cache
                WHERE team_id = :team_id
                  AND expires_at > now()
                  AND requested_model = :requested_model
                  AND response_format_digest = :response_format_digest
                  AND prompt_version_id IS NOT DISTINCT FROM CAST(:prompt_version_id AS uuid)
                ORDER BY embedding <=> CAST(:embedding AS vector)
                LIMIT 3
                """
            ),
            {
                "embedding": vector,
                "team_id": str(team_id),
                "requested_model": requested_model,
                "response_format_digest": response_format_digest,
                "prompt_version_id": str(prompt_version_id) if prompt_version_id else None,
            },
        )
        for row in result.mappings():
            similarity = float(row["similarity"] or 0)
            version = row["prompt_version_id"]
            if similarity < threshold:
                continue
            stored_version = UUID(str(version)) if version is not None else None
            if not _prompt_version_matches(stored_version, prompt_version_id):
                continue
            entry = await self._session.get(SemanticCacheEntry, row["id"])
            if entry is None:
                continue
            entry.hit_count += 1
            await self._session.flush()
            return CachedCompletion(dict(row["response_payload"]), similarity, entry.id)
        return None

    async def store(
        self,
        *,
        team_id: UUID,
        cache_key: str,
        request_text: str,
        embedding: list[float],
        response_payload: dict[str, Any],
        threshold: float,
        ttl_seconds: int,
        provider_model_id: UUID | None,
        prompt_version_id: UUID | None,
        requested_model: str,
        response_format_digest: str,
    ) -> None:
        existing = await self._session.scalar(
            select(SemanticCacheEntry).where(
                SemanticCacheEntry.team_id == team_id,
                SemanticCacheEntry.cache_key == cache_key,
            )
        )
        expires = datetime.now(UTC) + timedelta(seconds=max(ttl_seconds, 1))
        digest = hashlib.sha256(request_text.encode("utf-8")).hexdigest()
        if existing is None:
            self._session.add(
                SemanticCacheEntry(
                    id=uuid4(),
                    team_id=team_id,
                    cache_key=cache_key,
                    request_text=request_text,
                    embedding=embedding,
                    embedding_model=EMBEDDING_MODEL_NAME,
                    source_text_hash=digest,
                    provider_model_id=provider_model_id,
                    prompt_version_id=prompt_version_id,
                    requested_model=requested_model,
                    response_format_digest=response_format_digest,
                    response_payload=response_payload,
                    similarity_threshold=Decimal(str(threshold)),
                    expires_at=expires,
                )
            )
        else:
            existing.request_text = request_text
            existing.embedding = embedding
            existing.response_payload = response_payload
            existing.expires_at = expires
            existing.similarity_threshold = Decimal(str(threshold))
            existing.provider_model_id = provider_model_id
            existing.prompt_version_id = prompt_version_id
            existing.requested_model = requested_model
            existing.response_format_digest = response_format_digest
        await self._session.flush()

    async def hit_rate(self) -> dict[str, Any]:
        total = int(await self._session.scalar(select(func.count()).select_from(RequestTrace)) or 0)
        hits = int(
            await self._session.scalar(
                select(func.count()).select_from(RequestTrace).where(RequestTrace.is_cache_hit.is_(True))
            )
            or 0
        )
        return {
            "cache_hits": hits,
            "cache_requests": total,
            "cache_hit_rate": (hits / total) if total else 0.0,
        }


class SqlAlchemyPromptRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def resolve_active(self, team_id: UUID, slug: str) -> ResolvedPrompt | None:
        prompt = await self._session.scalar(
            select(Prompt).where(Prompt.team_id == team_id, Prompt.slug == slug, Prompt.status == "active")
        )
        if prompt is None or prompt.active_version_id is None:
            return None
        version = await self._session.get(PromptVersion, prompt.active_version_id)
        if version is None:
            return None
        return ResolvedPrompt(
            prompt_id=prompt.id,
            version_id=version.id,
            slug=prompt.slug,
            version_number=version.version_number,
            system_prompt=version.system_prompt,
            user_template=version.user_template,
        )

    async def list_prompts(self, team_id: UUID | None = None) -> list[dict[str, Any]]:
        stmt = select(Prompt).order_by(Prompt.created_at.desc()).limit(100)
        if team_id is not None:
            stmt = stmt.where(Prompt.team_id == team_id)
        rows = (await self._session.scalars(stmt)).all()
        result = []
        for row in rows:
            versions = (
                await self._session.scalars(
                    select(PromptVersion)
                    .where(PromptVersion.prompt_id == row.id)
                    .order_by(PromptVersion.version_number.desc())
                )
            ).all()
            result.append(
                {
                    "id": str(row.id),
                    "team_id": str(row.team_id),
                    "name": row.name,
                    "slug": row.slug,
                    "status": row.status,
                    "active_version_id": str(row.active_version_id) if row.active_version_id else None,
                    "versions": [
                        {
                            "id": str(version.id),
                            "version_number": version.version_number,
                            "status": version.status,
                            "system_prompt": version.system_prompt,
                            "user_template": version.user_template,
                            "variables": version.variables,
                        }
                        for version in versions
                    ],
                }
            )
        return result

    async def create_prompt(
        self, *, team_id: UUID, name: str, slug: str, description: str | None
    ) -> dict[str, Any]:
        row = Prompt(id=uuid4(), team_id=team_id, name=name, slug=slug, description=description)
        self._session.add(row)
        await self._session.flush()
        return {"id": str(row.id), "team_id": str(team_id), "name": name, "slug": slug, "status": row.status}

    async def add_version(
        self,
        *,
        prompt_id: UUID,
        system_prompt: str | None,
        user_template: str | None,
        variables: dict[str, Any],
    ) -> dict[str, Any]:
        latest = await self._session.scalar(
            select(func.max(PromptVersion.version_number)).where(PromptVersion.prompt_id == prompt_id)
        )
        version = PromptVersion(
            id=uuid4(),
            prompt_id=prompt_id,
            version_number=int(latest or 0) + 1,
            system_prompt=system_prompt,
            user_template=user_template,
            variables=variables,
            status="draft",
        )
        self._session.add(version)
        await self._session.flush()
        return {
            "id": str(version.id),
            "prompt_id": str(prompt_id),
            "version_number": version.version_number,
            "status": version.status,
        }

    async def promote_version(self, prompt_id: UUID, version_id: UUID) -> dict[str, Any]:
        prompt = await self._session.get(Prompt, prompt_id)
        version = await self._session.get(PromptVersion, version_id)
        if prompt is None or version is None or version.prompt_id != prompt_id:
            raise ValueError("prompt version not found")
        version.status = "published"
        prompt.active_version_id = version.id
        await self._session.flush()
        return {
            "prompt_id": str(prompt_id),
            "active_version_id": str(version_id),
            "version_number": version.version_number,
        }


class SqlAlchemyEvalJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_dataset(
        self, *, team_id: UUID, name: str, description: str | None, cases: list[dict[str, Any]]
    ) -> dict[str, Any]:
        dataset = EvalDataset(id=uuid4(), team_id=team_id, name=name, description=description)
        self._session.add(dataset)
        await self._session.flush()
        for case in cases:
            self._session.add(
                EvalCase(
                    id=uuid4(),
                    dataset_id=dataset.id,
                    input_data=case.get("input_data") or case,
                    expected_output=case.get("expected_output"),
                    evaluation_criteria=case.get("evaluation_criteria") or {},
                )
            )
        await self._session.flush()
        return {"id": str(dataset.id), "team_id": str(team_id), "name": name, "case_count": len(cases)}

    async def list_datasets(self, team_id: UUID | None = None) -> list[dict[str, Any]]:
        stmt = select(EvalDataset).order_by(EvalDataset.created_at.desc()).limit(100)
        if team_id is not None:
            stmt = stmt.where(EvalDataset.team_id == team_id)
        rows = (await self._session.scalars(stmt)).all()
        return [
            {"id": str(row.id), "team_id": str(row.team_id), "name": row.name, "status": row.status}
            for row in rows
        ]

    async def create_run(
        self,
        *,
        team_id: UUID,
        dataset_id: UUID,
        name: str,
        configuration: dict[str, Any],
    ) -> dict[str, Any]:
        run = EvalRun(
            id=uuid4(),
            team_id=team_id,
            dataset_id=dataset_id,
            name=name,
            status="queued",
            configuration=configuration,
        )
        self._session.add(run)
        await self._session.flush()
        return {"id": str(run.id), "status": run.status, "name": run.name}

    async def get_run(self, run_id: UUID) -> dict[str, Any] | None:
        run = await self._session.get(EvalRun, run_id)
        if run is None:
            return None
        results = (
            await self._session.scalars(select(EvalResult).where(EvalResult.eval_run_id == run_id))
        ).all()
        grouped: dict[str, dict[str, Any]] = {}
        for row in results:
            key = f"{row.prompt_version_id}:{row.model_id}"
            bucket = grouped.setdefault(
                key,
                {
                    "prompt_version_id": str(row.prompt_version_id) if row.prompt_version_id else None,
                    "model_id": str(row.model_id),
                    "cases": 0,
                    "accuracy_total": 0.0,
                    "latency_total": 0,
                    "cost_total": 0.0,
                },
            )
            bucket["cases"] += 1
            bucket["accuracy_total"] += float(row.accuracy_score or 0)
            bucket["latency_total"] += int(row.latency_ms or 0)
            bucket["cost_total"] += float(row.cost_amount or 0)
        comparison = []
        for bucket in grouped.values():
            cases = max(bucket["cases"], 1)
            comparison.append(
                {
                    "prompt_version_id": bucket["prompt_version_id"],
                    "model_id": bucket["model_id"],
                    "accuracy": bucket["accuracy_total"] / cases,
                    "avg_latency_ms": bucket["latency_total"] / cases,
                    "avg_cost": bucket["cost_total"] / cases,
                    "cases": bucket["cases"],
                }
            )
        return {
            "id": str(run.id),
            "team_id": str(run.team_id),
            "dataset_id": str(run.dataset_id),
            "name": run.name,
            "status": run.status,
            "configuration": run.configuration,
            "error_summary": run.error_summary,
            "comparison": comparison,
        }

    async def list_runs(self, team_id: UUID | None = None) -> list[dict[str, Any]]:
        stmt = select(EvalRun).order_by(EvalRun.created_at.desc()).limit(50)
        if team_id is not None:
            stmt = stmt.where(EvalRun.team_id == team_id)
        rows = (await self._session.scalars(stmt)).all()
        return [
            {
                "id": str(row.id),
                "team_id": str(row.team_id),
                "name": row.name,
                "status": row.status,
                "dataset_id": str(row.dataset_id),
            }
            for row in rows
        ]

    async def mark_run(self, run_id: UUID, *, status: str, error_summary: str | None = None) -> None:
        run = await self._session.get(EvalRun, run_id)
        if run is None:
            return
        run.status = status
        run.error_summary = error_summary
        if status == "running":
            run.started_at = datetime.now(UTC)
        if status in {"completed", "failed", "cancelled"}:
            run.completed_at = datetime.now(UTC)
        await self._session.flush()

    async def add_result(self, payload: dict[str, Any]) -> None:
        self._session.add(
            EvalResult(
                id=uuid4(),
                eval_run_id=UUID(str(payload["eval_run_id"])),
                eval_case_id=UUID(str(payload["eval_case_id"])),
                model_id=UUID(str(payload["model_id"])),
                prompt_version_id=(
                    UUID(str(payload["prompt_version_id"])) if payload.get("prompt_version_id") else None
                ),
                actual_output=payload.get("actual_output"),
                accuracy_score=(
                    Decimal(str(payload["accuracy_score"]))
                    if payload.get("accuracy_score") is not None
                    else None
                ),
                latency_ms=payload.get("latency_ms"),
                input_tokens=payload.get("input_tokens"),
                output_tokens=payload.get("output_tokens"),
                cost_amount=(
                    Decimal(str(payload["cost_amount"])) if payload.get("cost_amount") is not None else None
                ),
                currency=payload.get("currency"),
                evaluation_metrics=payload.get("evaluation_metrics") or {},
                status=str(payload.get("status") or "success"),
                error_message=payload.get("error_message"),
            )
        )
        await self._session.flush()

    async def load_run_work(self, run_id: UUID) -> dict[str, Any] | None:
        run = await self._session.get(EvalRun, run_id)
        if run is None:
            return None
        cases = (
            await self._session.scalars(select(EvalCase).where(EvalCase.dataset_id == run.dataset_id))
        ).all()
        models = (await self._session.scalars(select(ProviderModel))).all()
        return {
            "run_id": str(run.id),
            "team_id": str(run.team_id),
            "configuration": run.configuration,
            "cases": [
                {
                    "id": str(case.id),
                    "input_data": case.input_data,
                    "expected_output": case.expected_output,
                }
                for case in cases
            ],
            "models": [
                {
                    "id": str(model.id),
                    "model_name": model.model_name,
                    "provider_id": str(model.provider_id),
                }
                for model in models
            ],
        }


class SqlAlchemyShadowRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(self, payload: dict[str, Any]) -> None:
        self._session.add(
            ShadowComparison(
                id=uuid4(),
                team_id=UUID(str(payload["team_id"])),
                request_id=str(payload["request_id"]),
                live_model=str(payload.get("live_model") or ""),
                candidate_model=str(payload.get("candidate_model") or ""),
                live_latency_ms=payload.get("live_latency_ms"),
                candidate_latency_ms=payload.get("candidate_latency_ms"),
                live_cost_inr=(
                    Decimal(str(payload["live_cost_inr"])) if payload.get("live_cost_inr") is not None else None
                ),
                candidate_cost_inr=(
                    Decimal(str(payload["candidate_cost_inr"]))
                    if payload.get("candidate_cost_inr") is not None
                    else None
                ),
                outputs_match=payload.get("outputs_match"),
                status=str(payload.get("status") or "completed"),
                record_metadata=payload.get("metadata") or {},
            )
        )
        await self._session.flush()

    async def report(self) -> dict[str, Any]:
        rows = (
            await self._session.scalars(
                select(ShadowComparison).order_by(ShadowComparison.created_at.desc()).limit(100)
            )
        ).all()
        completed = [row for row in rows if row.status == "completed"]
        matches = [row for row in completed if row.outputs_match]
        return {
            "comparisons": [
                {
                    "id": str(row.id),
                    "request_id": row.request_id,
                    "live_model": row.live_model,
                    "candidate_model": row.candidate_model,
                    "live_latency_ms": row.live_latency_ms,
                    "candidate_latency_ms": row.candidate_latency_ms,
                    "outputs_match": row.outputs_match,
                    "status": row.status,
                    "error_code": (row.record_metadata or {}).get("error_code"),
                }
                for row in rows
            ],
            "completed": len(completed),
            "match_rate": (len(matches) / len(completed)) if completed else 0.0,
        }


def cache_key_for(team_id: UUID, request_text: str, model: str, extra: str) -> str:
    material = f"{team_id}|{model}|{extra}|{request_text}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _prompt_version_matches(stored: UUID | None, requested: UUID | None) -> bool:
    return stored == requested

"""Team and API-key management use cases."""

from __future__ import annotations

import re
from uuid import UUID

from domain.tomato.api_keys import api_key_prefix, generate_raw_api_key
from domain.tomato.errors import TomatoValidationError

from application.tomato.api_key_hashing import hash_api_key
from application.tomato.ports import ApiKeyRepository, CatalogueRepository, TeamRepository

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def slugify_team_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "team"


class TeamManagement:
    def __init__(
        self,
        teams: TeamRepository,
        keys: ApiKeyRepository,
        catalogue: CatalogueRepository,
        pepper: str,
    ) -> None:
        self._teams = teams
        self._keys = keys
        self._catalogue = catalogue
        self._pepper = pepper

    async def create_team(self, *, name: str, slug: str | None, description: str | None) -> dict:
        cleaned_name = name.strip()
        if not cleaned_name:
            raise TomatoValidationError("team name is required", code="invalid_team_name")
        cleaned_slug = (slug or slugify_team_name(cleaned_name)).strip().lower()
        if not _SLUG_RE.fullmatch(cleaned_slug):
            raise TomatoValidationError("team slug is invalid", code="invalid_team_slug")
        team = await self._teams.create_team(
            name=cleaned_name, slug=cleaned_slug, description=description
        )
        await self._catalogue.ensure_team_routing(team.id, "cheapest")
        return _team_payload(team)

    async def list_teams(self) -> list[dict]:
        return [_team_payload(team) for team in await self._teams.list_teams()]

    async def get_team(self, team_id: UUID) -> dict | None:
        team = await self._teams.get_team(team_id)
        return None if team is None else _team_payload(team)

    async def update_team(self, team_id: UUID, *, name: str | None, status: str | None) -> dict | None:
        if status is not None and status not in {"active", "suspended", "disabled"}:
            raise TomatoValidationError("invalid team status", code="invalid_team_status")
        team = await self._teams.update_team(team_id, name=name, status=status)
        return None if team is None else _team_payload(team)

    async def create_api_key(self, team_id: UUID, name: str) -> dict:
        team = await self._teams.get_team(team_id)
        if team is None:
            raise TomatoValidationError("team not found", code="team_not_found")
        raw = generate_raw_api_key()
        record = await self._keys.create_key(
            team_id=team_id,
            name=name.strip() or "default",
            key_prefix=api_key_prefix(raw),
            key_hash=hash_api_key(raw, self._pepper),
        )
        return {
            "id": str(record.id),
            "team_id": str(record.team_id),
            "name": record.name,
            "key_prefix": record.key_prefix,
            "status": record.status,
            "api_key": raw,
        }

    async def list_api_keys(self, team_id: UUID) -> list[dict]:
        rows = await self._keys.list_for_team(team_id)
        return [
            {
                "id": str(row.id),
                "team_id": str(row.team_id),
                "name": row.name,
                "key_prefix": row.key_prefix,
                "status": row.status,
            }
            for row in rows
        ]

    async def revoke_api_key(self, team_id: UUID, key_id: UUID) -> bool:
        return await self._keys.revoke(team_id, key_id)


def _team_payload(team: object) -> dict:
    return {
        "id": str(team.id),
        "name": team.name,
        "slug": team.slug,
        "status": team.status,
        "description": team.description,
        "default_routing_policy_id": (
            str(team.default_routing_policy_id) if team.default_routing_policy_id else None
        ),
    }

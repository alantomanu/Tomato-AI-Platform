#!/usr/bin/env bash
# Prepare Postgres/Redis and migrate for full-stack Playwright E2E (local Docker).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
  echo "Skipping Docker prepare in CI (use service containers + env)."
  exit 0
fi

if ! docker info &>/dev/null; then
  echo "Docker is not running. Start Docker Desktop, then: uv run infra-up" >&2
  exit 1
fi

cd "$ROOT"
uv run infra-up
bash scripts/ensure-integration-test-database.sh
pnpm run db:migrate

echo "Full-stack E2E infrastructure ready."

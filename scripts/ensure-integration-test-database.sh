#!/usr/bin/env bash
# Create the integration-test Postgres database on local Docker if missing.
set -euo pipefail

if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
  echo "Skipping local Docker test DB setup in CI."
  exit 0
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE=(docker compose -f "$ROOT/infra/compose/docker-compose.yml" -f "$ROOT/infra/compose/dev/docker-compose.override.yml")
ENV_ARGS=(--env-file "$ROOT/infra/compose/.env")
if [[ -f "$ROOT/infra/compose/dev/.env" ]]; then
  ENV_ARGS+=(--env-file "$ROOT/infra/compose/dev/.env")
fi

if [[ -f "$ROOT/infra/compose/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/infra/compose/.env"
  set +a
fi

POSTGRES_USER="${POSTGRES_USER:-fsdp_user}"
POSTGRES_DB="${POSTGRES_DB:-fsdp_platform}"
POSTGRES_TEST_DB="${POSTGRES_TEST_DB:-fsdp_platform_test}"

if ! "${COMPOSE[@]}" "${ENV_ARGS[@]}" ps postgres --status running &>/dev/null; then
  echo "Postgres is not running. Start infrastructure with: uv run infra-up" >&2
  exit 1
fi

exists="$("${COMPOSE[@]}" "${ENV_ARGS[@]}" exec -T postgres \
  psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc \
  "SELECT 1 FROM pg_database WHERE datname = '${POSTGRES_TEST_DB}'" | tr -d '[:space:]')"

if [[ "$exists" != "1" ]]; then
  echo "Creating database ${POSTGRES_TEST_DB} ..."
  "${COMPOSE[@]}" "${ENV_ARGS[@]}" exec -T postgres \
    psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "CREATE DATABASE ${POSTGRES_TEST_DB};"
else
  echo "Database ${POSTGRES_TEST_DB} already exists."
fi

echo "Ensuring pgvector and btree_gist on ${POSTGRES_DB} and ${POSTGRES_TEST_DB} ..."
"${COMPOSE[@]}" "${ENV_ARGS[@]}" exec -T postgres \
  psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS btree_gist;"
"${COMPOSE[@]}" "${ENV_ARGS[@]}" exec -T postgres \
  psql -U "$POSTGRES_USER" -d "$POSTGRES_TEST_DB" -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS btree_gist;"

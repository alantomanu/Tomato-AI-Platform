# Local development

How to run Tomato AI Platform on your machine.

## Prerequisites

| Tool | Version |
|------|---------|
| Node.js | ≥ 20.9 |
| pnpm | ≥ 8 |
| Python | 3.11+ with [uv](https://docs.astral.sh/uv/) |
| Docker | Compose v2 |

## Install

```bash
pnpm install
uv sync
```

## Infrastructure

Local compose env is already written:

```bash
uv run infra-up
```

| Service | Port |
|---------|------|
| PostgreSQL + pgvector | 5432 (`fsdp_platform` / `fsdp_user` / `fsdp_password`) |
| Redis | 6379 |

## Apps

Required env files are already present for local development.

```bash
pnpm run db:migrate
pnpm run dev:api      # http://localhost:8000
pnpm run dev:admin    # http://localhost:3000
```

`apps/api/.env` and `apps/admin-web/.env` share the same bootstrap client id/secret so the admin BFF can call the API.

## Build

```bash
pnpm run build
```

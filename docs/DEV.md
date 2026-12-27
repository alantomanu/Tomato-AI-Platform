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
pnpm run dev:worker
pnpm run dev:admin    # http://localhost:3000
pnpm run dev:refund   # http://localhost:8010
```

Gateway contract:

- `POST /v1/chat/completions` with `Authorization: Bearer <tomato_api_key>`
- `POST /api/eval/team` and `GET /api/eval/providers` when `TOMATO_EVAL_HOOKS=1`
- Chaos: `X-Tomato-Chaos: fail-provider=gemini` or `groq`
- Default catalogue models: `gemini-3.5-flash` and `openai/gpt-oss-20b` (`TOMATO_GEMINI_MODEL`, `TOMATO_GROQ_MODEL`)

The API serves live completions even if the worker is stopped. Start the worker so traces and usage appear on the dashboard.

`apps/api/.env` and `apps/admin-web/.env` share the same bootstrap client id/secret so the admin BFF can call the API.

## Build

```bash
pnpm run build
```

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

Copy example env files and add provider keys:

```bash
cp apps/api/.env.example apps/api/.env
cp apps/worker/.env.example apps/worker/.env
cp apps/admin-web/.env.example apps/admin-web/.env
cp apps/refund-api/.env.example apps/refund-api/.env
```

Set `GEMINI_API_KEY`, `GROQ_API_KEY`, `TOMATO_EVAL_HOOKS=1`, and `TOMATO_CHAOS_ENABLED=1` in `apps/api/.env`. Put the same provider keys in `apps/worker/.env` so eval and shadow jobs can call models.

## Infrastructure

```bash
uv run infra-up
```

| Service | Port |
|---------|------|
| PostgreSQL + pgvector | 5432 |
| Redis | 6379 |

## Apps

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
- MCP: `POST /mcp` with JSON-RPC `tools/call` for `top_spending_team`, `spend_by_team`, and `gateway_health`

The API serves live completions even if the worker is stopped. Start the worker so traces and usage appear on the dashboard.

`apps/api/.env` and `apps/admin-web/.env` share the same bootstrap client id/secret so the admin BFF can call the API.

Set `TOMATO_API_KEY` in `apps/refund-api/.env` to a team key from the dashboard or `POST /api/eval/team`.

## Build

```bash
pnpm run build
```

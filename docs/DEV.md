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

The worker stays a background process locally. On Render free, deploy it as a **Web Service** with start command `cd apps/worker && uv run python -m worker.main` and health path `/health`. Render injects `PORT`; the worker then serves `GET /health`. Hosted Postgres URLs may be `postgresql://...`; API and worker rewrite them to `postgresql+asyncpg://` at startup.

Render Free has no Pre-Deploy Command. Run Alembic from the **API start command** so tables exist before Uvicorn boots:

```bash
cd apps/api && uv run alembic upgrade head && uv run uvicorn api.main:app --host 0.0.0.0 --port $PORT
```

Admin-web on Render: do **not** use `corepack enable`. Node `22.12.0` ships an old Corepack that fails with `Cannot find matching keyid`. Use:

```bash
npm install -g pnpm@8.15.0 && pnpm install --frozen-lockfile && pnpm --filter @fsdp/admin-web build
```

Start with `pnpm --filter @fsdp/admin-web start`. Set `NODE_VERSION` to `22.24.0` or leave it unset.

Admin-web `API_BASE_URL` must be the FastAPI origin, for example `https://tomato-ai-platform-31o2.onrender.com`. The API CORS origin must be the admin origin. Render injects `RENDER_EXTERNAL_HOSTNAME` so the API accepts its own public Host header.

Gateway contract:

- `POST /v1/chat/completions` with `Authorization: Bearer <tomato_api_key>`
- `POST /api/eval/team` and `GET /api/eval/providers` when `TOMATO_EVAL_HOOKS=1`
- Chaos: `X-Tomato-Chaos: fail-provider=gemini` or `groq`
- Default catalogue models: `gemini-3.5-flash` and `openai/gpt-oss-20b` (`TOMATO_GEMINI_MODEL`, `TOMATO_GROQ_MODEL`)
- MCP: `POST /mcp` with JSON-RPC `tools/call` for `top_spending_team`, `spend_by_team`, and `gateway_health`

The API serves live completions even if the worker is stopped. Start the worker so traces and usage appear on the dashboard.

`apps/api/.env` and `apps/admin-web/.env` share the same bootstrap client id/secret so the admin BFF can call the API.

Copy `apps/refund-api/.env.example` to `apps/refund-api/.env` and set `TOMATO_API_KEY` to a team key from the dashboard or `POST /api/eval/team`. The refund agent listens on http://localhost:8010.

## Build

```bash
pnpm run build
```

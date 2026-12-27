# Tomato AI Platform

OpenAI-compatible LLM gateway for Tomato product teams, with routing, fallbacks, semantic cache, guardrails, budgets, a prompt registry, evals, async tracing, and a refund-resolution agent that calls models only through the gateway.

Architecture: [ARCHITECTURE.md](./ARCHITECTURE.md)

## Live deployment

| Surface | URL |
|---|---|
| Admin UI | https://tomato-ai-platform-2.onrender.com |
| Gateway / control plane | https://tomato-ai-platform-31o2.onrender.com |
| Trace worker | https://tomato-ai-platform-1-xvuz.onrender.com |
| Refund agent | https://tomato-refund.onrender.com |
| Source | https://github.com/alantomanu/Tomato-AI-Platform |

Eval hooks and the chaos header are enabled on this deployment.

## Judge contract

```http
POST /v1/chat/completions
Authorization: Bearer <team_api_key>
```

Supports `stream: true` (SSE) and tool calls. Unknown model names, including `"model": "auto"`, route by the team's policy: `cheapest`, `fastest`, or `best_quality`.

Chaos hook, one request only:

```http
X-Tomato-Chaos: fail-provider=gemini
```

`GET /api/eval/providers` returns the names this header accepts:

```json
{ "providers": ["gemini", "groq"] }
```

Create a team and key when `TOMATO_EVAL_HOOKS=1`:

```http
POST /api/eval/team
Content-Type: application/json

{ "rpm": 60, "budget_inr": 100, "blocked_topics": ["weapons"] }
```

```json
{ "api_key": "..." }
```

Example:

```bash
curl -sS https://tomato-ai-platform-31o2.onrender.com/api/eval/providers

curl -sS -X POST https://tomato-ai-platform-31o2.onrender.com/v1/chat/completions \
  -H "Authorization: Bearer $TOMATO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"Reply with pong."}]}'
```

## What shipped

| ID | Capability |
|---|---|
| M1 | Chat completions, SSE streaming, and tool calls across Gemini and Groq. Per-team API keys. |
| M2 | Per-team routing, retries with backoff, circuit breaker, automatic fallback on 429 / 5xx / timeout. Chaos header still succeeds via fallback. |
| M3 | Per-team token and INR budgets, per-key RPM, HTTP 429. Usage uses provider-reported tokens. |
| M4 | Embedding semantic cache in Postgres + pgvector, per-team isolation, TTL, similarity threshold, hit-rate metric. |
| M5 | PII redaction for phone, email, Aadhaar, and PAN before the provider and in logs. Blocked topics. JSON Schema validation with one repair retry. Hindi Devanagari digits fold into the same PII patterns. |
| M6 | Versioned prompts with variables, eval datasets, v1 vs v2 comparison across two models, promote without a deploy. |
| M7 | Async traces (route, provider, tokens, INR, latency, cache hit, fallback). Dashboard p50, p95, error rate, spend by team. |
| M8 | Refund agent with tools on a mock orders database, gateway-only LLM calls, traces visible in admin. |
| G1 | Admin UI for teams, keys, budgets, routing, guardrails, traces, usage, prompts, and evals. |
| G2 | 50 concurrent streams, gateway overhead p95 under 50 ms with provider time excluded. |
| G3 | Optional shadow traffic to a candidate model, with a comparison report. |
| Bonus | Hindi PII folding. Read-only MCP tools at `POST /mcp`. |

## Walkthrough notes

- **Hot path ends** when the gateway writes the completion or SSE stream. Trace, usage, eval, and shadow work leave through Redis Streams. The request does not wait on the worker.
- **Circuit breaker** starts closed. Consecutive provider failures open it for a cooldown. After cooldown it half-opens and allows a probe. A successful probe closes it; a failed probe opens it again. Chaos failures stay on that request and do not trip the breaker.
- **Cache correctness**: exact hits use a key of team, requested model, prompt version, and response format. Semantic hits stay inside the same team, TTL, similarity threshold, and prompt version. Streaming and tool-call requests skip the cache. Another team never reads this team's rows.
- **10x traffic** saturates provider quotas and gateway concurrency first, then Redis RPM / budget counters, then the trace worker.

## Load test (G2)

Gateway overhead with fake providers, provider time excluded:

```bash
# Start a fake-provider gateway, then:
TOMATO_GATEWAY_URL=http://127.0.0.1:8001 node scripts/tomato-g2-run.mjs
```

Local measurement: 50 concurrent streams, 4 Uvicorn workers, concurrent warmup.

| Metric | Value |
|---|---|
| Success | 50/50 |
| p50 | 14.3 ms |
| p95 | 17.8 ms |
| Target | p95 under 50 ms |

## Requirements

- Node.js 20+, pnpm 8+
- Python 3.11+, [uv](https://docs.astral.sh/uv/)
- Docker Compose (PostgreSQL with pgvector, Redis)
- `GEMINI_API_KEY` and `GROQ_API_KEY`

## Run locally

```bash
pnpm install
uv sync
uv run infra-up
pnpm run db:migrate
```

Copy the example env files and fill provider keys:

- `apps/api/.env.example` → `apps/api/.env`
- `apps/worker/.env.example` → `apps/worker/.env`
- `apps/admin-web/.env.example` → `apps/admin-web/.env`
- `apps/refund-api/.env.example` → `apps/refund-api/.env`

Set `TOMATO_EVAL_HOOKS=1` and `TOMATO_CHAOS_ENABLED=1` on the API for judge tests.

```bash
pnpm run dev:api      # http://localhost:8000
pnpm run dev:worker
pnpm run dev:admin    # http://localhost:3000
pnpm run dev:refund   # http://localhost:8010
```

The gateway still serves completions if the worker is stopped. Start the worker so traces, usage, evals, and shadow comparisons persist.

Issue a refund-agent key from the admin Teams page or `POST /api/eval/team`, then set `TOMATO_API_KEY` in `apps/refund-api/.env`.

More local detail: [docs/DEV.md](./docs/DEV.md)

## Tests

```bash
pnpm test
pnpm test:e2e
```

## MCP

`GET /mcp` lists tools. `POST /mcp` accepts JSON-RPC `tools/call` for `top_spending_team`, `spend_by_team`, and `gateway_health`. MCP posts do not use browser CSRF cookies. Yesterday uses Asia/Kolkata.

## Deploy

Postgres, Redis, API, worker, admin-web, and refund-api deploy as separate services from this repo.

API start command on hosts without a pre-deploy step:

```bash
cd apps/api && uv run alembic upgrade head && uv run uvicorn api.main:app --host 0.0.0.0 --port $PORT
```

Worker on a free web service:

```bash
cd apps/worker && uv run python -m worker.main
```

Health path: `/health`. Render injects `PORT`. Hosted `postgresql://` URLs rewrite to `postgresql+asyncpg://` at startup.

Admin-web build:

```bash
npm install -g pnpm@8.15.0 && pnpm install --frozen-lockfile && pnpm --filter @fsdp/admin-web build
```

Set admin `API_BASE_URL` to the API origin and API CORS to the admin origin.

## Layout

| Path | Role |
|---|---|
| `apps/api` | Gateway and control plane |
| `apps/worker` | Trace, usage, eval, and shadow consumers |
| `apps/admin-web` | Operator dashboard |
| `apps/refund-api` | Refund agent and chat page |
| `packages/domain` | Routing, circuit breaker, guardrails |
| `packages/application` | Chat orchestration, registry, MCP tools |
| `packages/infrastructure` | Providers, Redis, Postgres, pgvector |

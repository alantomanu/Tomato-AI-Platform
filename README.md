# Tomato AI Platform

Hackathon build of Tomato's internal LLM gateway, control plane, evals, tracing, and refund-resolution agent.

**Living brief and decisions:** [docs/hackathon/CONTEXT.md](./docs/hackathon/CONTEXT.md)  
**Agent protocol:** [AGENTS.md](./AGENTS.md)

Admin dashboard and API for Tomato AI.

## Walkthrough notes

- The hot path ends when the gateway returns the completion or SSE stream. Traces, evals, and shadow comparisons leave through Redis Streams.
- The circuit breaker opens after consecutive provider failures, stays open for a cooldown, then half-opens for a probe. Chaos failures do not trip the breaker.
- Semantic cache never crosses teams. Hits require the configured similarity threshold, TTL, and matching prompt version. Tool calls skip the cache.
- At 10x traffic the first limits are provider quotas and gateway concurrency, then Redis RPM/budget counters, then the trace worker.
- Hindi PII folds Devanagari digits before the same phone, Aadhaar, PAN, and email redaction.
- MCP is read-only at `POST /mcp`. Ask `top_spending_team` for yesterday's highest-spend team.

Load test:

```bash
# Start a fake-provider gateway so provider time is excluded, then:
TOMATO_GATEWAY_URL=http://127.0.0.1:8001 node scripts/tomato-g2-run.mjs
```

G2 local measurement (50 concurrent streams, fake providers, 4 uvicorn workers, concurrent warmup):

| Metric | Value |
|---|---|
| Success | 50/50 |
| p50 | 14.3 ms |
| p95 | 17.8 ms |
| Target | p95 under 50 ms |

Provider time is excluded. Redis still owns live RPM, budgets, and provider counters.

## Requirements

- Node 20+, pnpm 8+
- Python 3.11+, [uv](https://docs.astral.sh/uv/)
- Docker (PostgreSQL with pgvector, Redis)

## Run locally

```bash
pnpm install
uv sync
uv run infra-up
pnpm run db:migrate
pnpm run dev:api      # http://localhost:8000
pnpm run dev:admin    # http://localhost:3000
```

Local env files are already in place:

- `apps/api/.env`
- `apps/admin-web/.env`
- `infra/compose/.env`
- `infra/compose/dev/.env`

More detail: [docs/DEV.md](./docs/DEV.md)

## Workspace packages

| Package | Location |
|---------|----------|
| `@fsdp/admin-web` | `apps/admin-web` |
| `@fsdp/design-tokens` | `packages/design-tokens` |
| `@fsdp/ui` | `packages/ui` |
| `@fsdp/web-config` | `packages/web-config` |

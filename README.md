# Tomato AI Platform

Hackathon build of Tomato's internal LLM gateway, control plane, evals, tracing, and refund-resolution agent.

**Living brief and decisions:** [docs/hackathon/CONTEXT.md](./docs/hackathon/CONTEXT.md)  
**Agent protocol:** [AGENTS.md](./AGENTS.md)

Admin dashboard and API for Tomato AI.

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

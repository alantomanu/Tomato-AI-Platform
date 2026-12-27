# Agent instructions — Tomato AI Platform

This repo is a **hackathon build** of Tomato's internal LLM platform. The owner should not have to restate the brief.

## Load this first

Before planning, answering architecture questions, or writing code:

1. Read [`docs/hackathon/CONTEXT.md`](./docs/hackathon/CONTEXT.md).
2. Follow [`docs/hackathon/README.md`](./docs/hackathon/README.md) for the update protocol.
3. Then apply the rest of the repo's engineering rules.

If `CONTEXT.md` is missing a fact the owner just stated in chat, **update the file in the same turn**.

## Source of truth

| Need | File |
|---|---|
| Problem, contract, M1–M8, scoring, decisions, progress | `docs/hackathon/CONTEXT.md` |
| How to keep that file current | `docs/hackathon/README.md` |
| Local run commands for the current boilerplate | `docs/DEV.md` |

Chat is for new information. `CONTEXT.md` is for persistence.

## Implementation defaults

- Keep **FastAPI** in `apps/api` unless `CONTEXT.md` records a later decision.
- Keep the judge contract **exact**: `POST /v1/chat/completions`, `POST /api/eval/team`, `GET /api/eval/providers`, header `X-Tomato-Chaos: fail-provider=<name>`, unknown model `"auto"` routes by team policy.
- Gateway hot path must not wait on traces or evals.
- Refund agent talks to LLMs only through the gateway.
- Do not commit secrets.

## Updating context

When the owner provides new project information, edit `docs/hackathon/CONTEXT.md`:

- Decisions → **Working decisions**
- Unresolved items → **Open questions**
- Shipped work → **Build progress**
- Every change → **Changelog** with today's date

Do not create a second competing brief elsewhere in the repo.

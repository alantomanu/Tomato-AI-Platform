# Tomato AI Platform — living hackathon context

This is the **source of truth** for the hackathon. Agents and humans read this file instead of restating the brief in chat.

**Protocol:** [`AGENTS.md`](../../AGENTS.md)  
**How to use / update:** [`docs/hackathon/README.md`](./README.md)

Last updated: **2026-12-27** (live audit)

---

## 1. Status

| Field | Value |
|---|---|
| Mode | Hackathon |
| Track | AI Engineer · Scale |
| Problem | Tomato AI Platform: the LLM gateway 40 teams ship on |
| Current repo baseline | Full-stack boilerplate: FastAPI (`apps/api`), worker (`apps/worker`), Next.js admin (`apps/admin-web`), Postgres + Redis |
| Working branch | `dev` (stay on the current feature branch; do not land substantive work on `main`) |
| Preferred implementation language | **FastAPI / Python** (owner decision; existing `apps/api`) |
| Public GitHub repo | Must be **public**, created **after** the brief unlocks |

When later messages add decisions, constraints, keys, deployment URLs, or architecture choices, **update this file in the same turn**. Do not leave new facts only in chat.

---

## 2. Problem

Tomato has **40 product teams** calling **5 LLM providers directly**.

Pain today:

- The bill is unpredictable.
- One provider outage took customer support down for **3 hours**.
- Nobody knows which prompt version is live.
- Customer phone numbers leak into logs.

**Build Tomato's internal AI platform:** an OpenAI-compatible gateway with routing, fallbacks, caching, guardrails, budgets, a prompt registry, evals, and tracing. Then prove it by running a **real agent** on it.

---

## 3. Architecture expected (multiple services)

| Service | Role |
|---|---|
| **Gateway (data plane)** | OpenAI-compatible API, streaming and tool calls, on the hot path |
| **Control plane + admin UI** | Teams, API keys, budgets, routing policies, prompt registry |
| **Async trace pipeline** | Gateway → queue → trace store. **Never blocks a request** |
| **Eval runner** | Background jobs that compare prompt versions and models |
| **Reference app** | Tomato refund-resolution agent that talks to LLMs **only** through the gateway |

Hot path ends at the gateway response. Traces, evals, and other side effects leave the request thread.

---

## 4. Tech stack

Any stack is allowed. Suggested:

- Gateway: Go, **Node**, or Python
- Control plane: Postgres
- Limits and cache: Redis
- Semantic cache vectors: pgvector or Qdrant
- Traces: ClickHouse, Postgres, or OpenSearch
- Queue: Redis Streams, Kafka, or SQS
- **At least 2 real LLM providers**

Owner decision for this build: keep **FastAPI** in `apps/api`. Do not introduce a Node.js gateway.

Existing local infra already in this repo: PostgreSQL with pgvector, Redis. See [`docs/DEV.md`](../DEV.md).

---

## 5. Required contract (exact — do not rename)

### Data plane

- `POST /v1/chat/completions`
- OpenAI-compatible
- `stream: true` supported
- Tool calls supported
- API key in `Authorization: Bearer <key>`
- Unknown model names (judges send `"model": "auto"`) **must route by the team's policy**

### Chaos hook (automated tests)

Header:

```http
X-Tomato-Chaos: fail-provider=<name>
```

That provider must be treated as failing **for that request**. With the chaos header on, requests must still succeed (fallback).

### Eval test hooks

Enable with an **env flag** on the deployment. Keep these paths and shapes **exactly**:

```http
POST /api/eval/team
```

Optional body:

```json
{ "rpm": 60, "budget_inr": 100, "blocked_topics": ["topic"] }
```

Creates a team with one key and returns:

```json
{ "api_key": "..." }
```

```http
GET /api/eval/providers
```

Returns:

```json
{ "providers": ["<name>", "..."] }
```

Provider names in this list are the names the chaos header accepts.

---

## 6. Core requirements

### Mandatory

| ID | Requirement |
|---|---|
| **M1** | Gateway: chat completions with streaming (SSE) and tool calls across **at least 2 providers** behind one API. Per-team API keys. |
| **M2** | Routing and resilience: per-route policy (**cheapest**, **fastest**, **best quality**). Automatic fallback on **429, 5xx, and timeouts**, with retries, backoff, and a **circuit breaker**. With the chaos header on, requests must still succeed. |
| **M3** | Budgets and rate limits: per-team **token** and **₹** budgets, per-key **requests per minute**, clear **429s**. Usage accounting matches **provider token counts**. |
| **M4** | Semantic cache: embedding-based, configurable similarity threshold and TTL, **isolated per team**, with a **hit-rate metric**. |
| **M5** | Guardrails: PII redaction (**phone, email, Aadhaar, PAN**) **before the provider and in logs**. Blocked-topics policy. JSON-schema output validation with **one automatic repair retry**. |
| **M6** | Prompt registry and evals: versioned prompts with variables, eval datasets, and runs comparing **prompt v1 vs v2** across **2 models** on **accuracy, latency, and cost**. Promote a version **without a deploy**. |
| **M7** | Observability: a trace per request (route, provider, tokens, ₹, latency, cache hit, fallback). Dashboard with **p50 and p95 latency**, **error rate**, and **spend by team**. |
| **M8** | Reference agent: a refund agent with tools on a **mock orders database**, running through the gateway, with its traces visible. |

### Good to have

| ID | Requirement |
|---|---|
| **G1** | Admin UI for teams, keys, budgets, and policies |
| **G2** | Load test: **50 concurrent streams**, gateway overhead **p95 under 50 ms** (provider time excluded). Numbers in the README. |
| **G3** | Shadow traffic to a candidate model, with a comparison report |

### Bonus

- MCP server over the platform (example: "which team spent the most yesterday?")
- A/B routing with online metrics
- PII detection for Hindi text

---

## 7. Evaluation checklist

| Area | What judges look for | Points |
|---|---|---|
| Gateway API | OpenAI compatibility, streaming, tool calls | 15 |
| Routing and resilience | Policies, fallback, circuit breaker under chaos tests | 15 |
| Budgets and limits | Correct accounting, enforcement, errors | 10 |
| Semantic cache | Hit rate, isolation, no wrong answers served | 8 |
| Guardrails | Redaction, policy, schema repair | 12 |
| Prompt registry and evals | Versioning, comparison runs, promotion | 12 |
| Observability | Async traces, dashboard, spend by team | 10 |
| Reference agent | Works end to end through the gateway | 8 |
| Engineering | Deployment, load test, docs, tests | 10 |
| Bonus | Any bonus feature, working live | +30 |

Walkthrough questions (be ready to answer from the implementation):

1. Where does the **hot path end**?
2. How does the **circuit breaker open and close**?
3. How do you stop the cache from **serving a wrong answer**?
4. What **breaks first at 10x traffic**?

---

## 8. Working decisions

Record choices here as soon as they are made. Empty cells mean "not decided yet".

| Topic | Decision | Date |
|---|---|---|
| Gateway language | FastAPI / Python (`apps/api`) | 2026-12-27 |
| Provider A | Gemini (`gemini`) | 2026-12-27 |
| Provider B | Groq (`groq`) | 2026-12-27 |
| Trace store | Postgres initially (`request_traces`) | 2026-12-27 |
| Queue | Redis already available locally; confirm for prod | |
| Semantic cache store | Postgres + pgvector, `gemini-embedding-2`, 3072 dims, no ANN index yet | 2026-12-27 |
| ORM / migrations | SQLAlchemy + Alembic | 2026-12-27 |
| Login | None for now | 2026-12-27 |
| Eval-hooks env flag name | `TOMATO_EVAL_HOOKS` | 2026-12-27 |
| Chaos env flag name | `TOMATO_CHAOS_ENABLED` | 2026-12-27 |
| Deployment target / public URL | Local only. GitHub repo is public: `https://github.com/alantomanu/Tomato-AI-Platform` | 2026-12-27 |
| Public GitHub contents | Remote `dev` still contains only `setup the base`. Tomato gateway/admin/refund work is local and uncommitted | 2026-12-27 |
| Chaos provider names returned by `/api/eval/providers` | `gemini`, `groq` (provider slugs) | 2026-12-27 |
| Refund-agent location in repo | `apps/refund-api` (backend + simple chat UI) | 2026-12-27 |
| Control-plane auth for admin UI | No login; writes gated by `TOMATO_ADMIN_MUTATIONS_ENABLED` | 2026-12-27 |
| Basic vs advanced phase | Basic phase live. Advanced phase in progress | 2026-12-27 |
| Trace queue | Redis Streams via existing eventing (`tomato.gateway.request.completed`) | 2026-12-27 |
| Default chat models | From env/DB catalogue, not hardcoded in business logic. Code default remains `gemini-3.5-flash`; local env may point Gemini at `gemini-3.5-flash-lite`. Groq default `openai/gpt-oss-20b`. Extra active catalogue rows stay eligible for `auto` | 2026-12-27 |
| Advanced phase scope | Hackathon-critical first: guardrails, cache, prompts, evals, smarter routing, richer observability/dashboard, then G2. A/B, shadow, Module 8 later | 2026-12-27 |
| Advanced implementation order | Observability slice → guardrails → cache → prompts → evals → live fastest/quality routing → dashboard → load test. Provider quotas and multi-model ranking start now so owner can insert catalogue rows | 2026-12-27 |
| `auto` routing | In-process ranking of eligible DB catalogue models. No separate decision API | 2026-12-27 |
| Provider quotas | Limits in Postgres `provider_rate_limits`; live RPM/RPD counters in Redis with TTL. Missing limits mean unlimited until rows are inserted | 2026-12-27 |
| Catalogue ownership | Owner may insert extra Gemini/Groq models, prices, and ranks in Postgres. Startup must not disable those rows | 2026-12-27 |
| Eval execution | API enqueues; Worker calls shared provider adapters; each hit is traced; progress via SSE; eval spend tracked separately from live team RPM/budget | 2026-12-27 |
| Prompt runtime | Optional Tomato prompt fields on `POST /v1/chat/completions`; OpenAI judge payloads stay unchanged | 2026-12-27 |

---

## 9. Constraints and non-negotiables

- Keep the required contract paths, header names, and JSON shapes **exact**.
- Gateway is the only LLM entry for the refund agent.
- Trace pipeline is async and must not block gateway responses.
- Semantic cache is **per team**. Never serve another team's cached answer.
- PII redaction happens **before** the provider call **and** in logs.
- Usage accounting uses **provider token counts**.
- Prompt promotion is a registry change, **not** a deploy.
- Eval hooks stay off unless the deployment env flag is on.
- Do not commit real API keys, provider secrets, or `.env` files.
- Hackathon GitHub repo must be public and created after the brief unlocks.

---

## 10. Build progress

Update this table as work lands.

| ID | Status | Notes |
|---|---|---|
| M1 Gateway | live locally | Chat, SSE, tools, hashed team keys, `model=auto`. Other unknown model names currently 400. |
| M2 Routing / fallback / circuit breaker | partial live | Chaos fallback works for `gemini` and `groq`. Policies exist. Fastest/quality use catalogue ranks. Circuit breaker is in Redis; chaos failures increment it. |
| M3 Budgets and rate limits | live locally | RPM 429 and INR budget 429 verified. Usage rows use provider token counts. Token limit exists in API, not in admin UI or eval hook. |
| M4 Semantic cache | schema only | Repeat identical prompts still hit providers. No hit-rate metric. |
| M5 Guardrails | not live | PII echoed back unredacted. Blocked topics stored, not enforced. JSON schema not validated or repaired. |
| M6 Prompt registry and evals | schema only | No prompt/eval APIs or promotion path. |
| M7 Observability dashboard | partial live | Async traces persist. Dashboard has p50/p95, error rate, total spend. Trace list omits provider, tokens, ₹, cache hit. No spend-by-team rollup. |
| M8 Refund agent | works with a team key | End-to-end refund + trace verified when `TOMATO_API_KEY` is set. Default `:8010` process currently has no `apps/refund-api/.env`. |
| G1 Admin UI | live locally | Teams, keys, routing, RPM, INR budget, traces, usage. Token budget and blocked topics are not on the Teams screen. |
| G2 Load test | not started | |
| G3 Shadow traffic | not started | |
| Bonus | not started | |
| Eval hooks + chaos header | live | `TOMATO_EVAL_HOOKS`, `X-Tomato-Chaos: fail-provider=<gemini\|groq>` |
| Public deployment | not started | |
| Live audit score (local) | ~51/100 | Mandatory gaps: M4, M5, M6, partial M7/M8/engineering. Bonus 0. Public GitHub does not yet contain the implementation. |

---

## 11. Open questions

- Where will this be deployed for judging?

---

## 12. Changelog

| Date | Change |
|---|---|
| 2026-12-27 | Stored the unlocked brief, required contract, scoring, and owner preference for Node.js. |
| 2026-12-27 | Owner chose FastAPI, Gemini + Groq, `gemini-embedding-2` at 3072 dims, pgvector cache without ANN indexes yet, and no login. Tomato schema implementation started. |
| 2026-12-27 | Implemented the 24-table Tomato schema in Alembic/SQLAlchemy. Providers seeded as `gemini` and `groq`. Vector ANN indexes stay deferred to save RAM until cache volume grows. |
| 2026-12-27 | Owner approved the basic development and test plans. Implementation started: API live gateway, Worker async persistence, dashboard, refund agent. Advanced cache/PII/prompt/eval work stays deferred. |
| 2026-12-27 | Basic phase is live locally: gateway chat/stream/tools, chaos fallback, eval hooks, Worker traces, admin dashboard, refund agent. Catalogue defaults moved to `gemini-3.5-flash` and `openai/gpt-oss-20b` after the previous model IDs disappeared from the providers. |
| 2026-12-27 | Advanced phase started. `auto` ranks all active DB catalogue models. Startup no longer disables owner-inserted models. Provider RPM/RPD live in Postgres with Redis TTL counters. Verify inserts via `GET /api/v1/tomato/models` and `GET /api/v1/tomato/provider-limits`. |
| 2026-12-27 | Live judge-contract audit: M1/M2/M3/eval hooks pass locally; M4/M5/M6 fail; M7 partial; refund agent works only with a configured team key. Estimated score ~51/100. Implementation is still uncommitted, so the public GitHub repo does not contain the gateway. |

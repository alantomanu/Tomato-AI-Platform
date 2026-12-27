# Architecture

Tomato AI Platform is a multi-service internal LLM platform. Product teams call one OpenAI-compatible gateway. The gateway authenticates a team key, applies budgets and guardrails, routes to Gemini or Groq, and returns the completion. Tracing, usage accounting, evals, and shadow comparisons run after the response.

## Services

```text
                         +----------------------+
                         |     Admin UI         |
                         |   apps/admin-web     |
                         +----------+-----------+
                                    |
                                    v
+------------------+     +----------+-----------+     +------------------+
|  Refund agent    |---->|  Gateway / control   |---->| Gemini, Groq     |
|  apps/refund-api |     |  apps/api            |     | LLM providers    |
+------------------+     +----+-----+-----+-----+     +------------------+
                              |     |     |
                     Redis    |     |     |  Postgres + pgvector
                     RPM,     |     |     |  teams, keys, catalogue,
                     budgets, |     |     |  prompts, cache, traces
                     circuits |     |     |
                              |     v     |
                              |  Redis Streams
                              |     |
                              |     v
                              |  Worker
                              |  apps/worker
                              |  traces, usage, evals, shadow
                              v
                           Dashboard reads
```

| Service | Role | Hot path? |
|---|---|---|
| Gateway (`apps/api`) | `POST /v1/chat/completions`, eval hooks, control-plane APIs, MCP | Yes |
| Admin UI (`apps/admin-web`) | Teams, keys, budgets, routing, prompts, evals, traces, spend | No |
| Worker (`apps/worker`) | Persist traces and usage; run eval and shadow jobs | No |
| Refund agent (`apps/refund-api`) | Tool-calling agent on a mock orders database | Calls the gateway |
| Postgres | Control plane, semantic cache vectors, traces, eval results | Gateway reads; worker writes traces |
| Redis | RPM, budgets, circuit state, provider quotas, streams | Yes for limits |

## Request path

The hot path is only the gateway request:

1. Authenticate `Authorization: Bearer <team key>`. Keys are stored hashed.
2. Enforce per-key and per-team RPM, token budget, and INR budget in Redis.
3. Redact PII in the inbound messages. Reject blocked topics with HTTP 403.
4. Resolve `model=auto` or an unknown model name through the team's routing policy.
5. Skip providers whose circuit is open. Honour `X-Tomato-Chaos: fail-provider=<name>` for this request only.
6. Check the semantic cache for non-stream, non-tool requests.
7. Call the selected provider with timeout, bounded retry, and backoff. On 429, 5xx, or timeout, fall back to the next eligible model.
8. Validate JSON Schema output and retry once with a repair prompt when needed.
9. Return the OpenAI-shaped JSON body or SSE stream.
10. Enqueue a trace event with a short timeout. Enqueue failure does not fail the client response.

The hot path ends at step 9. Steps after the response never block the caller.

## Routing and resilience

Each team has a default policy:

| Policy | Order |
|---|---|
| `cheapest` | Lowest input + output price, then catalogue priority |
| `fastest` | Observed latency rank when available, otherwise catalogue latency rank |
| `best_quality` | Highest quality rank |

Embedding-only catalogue rows never enter chat routing. Tool calls skip models without tool support. Streaming skips models without streaming support.

Retries apply to rate limits, unavailable providers, and timeouts. After the retry budget, the gateway tries the next ranked candidate.

### Circuit breaker

State lives in Redis, keyed by provider:

- **Closed**: requests flow. Consecutive failures increment a counter.
- **Open**: after `TOMATO_CIRCUIT_FAILURE_THRESHOLD` failures (default 5), the provider is skipped for `TOMATO_CIRCUIT_OPEN_SECONDS` (default 30).
- **Half-open**: after the cooldown, a limited probe is allowed. Success closes the circuit. Failure opens it again.

Chaos-injected failures stay on that request so fallback can be tested without opening the live circuit.

## Budgets and rate limits

- Per-key and per-team requests per minute return HTTP 429 `rate_limit_exceeded`.
- Token budget and monthly INR budget return HTTP 429 `budget_exceeded`.
- The gateway reserves estimated INR spend before the provider call and settles with provider-reported tokens afterwards.
- Usage rows store `usage_source=provider_reported`.
- Provider free-tier RPM / TPM / RPD limits live in Postgres. Live counters live in Redis with TTL.

## Semantic cache

Embeddings use `gemini-embedding-2` (3072 dimensions) stored in Postgres with pgvector.

An exact hit requires the same team and cache key. The cache key hashes requested model, response format, prompt version, and request text.

A semantic hit requires:

- Same team
- Unexpired TTL
- Similarity at or above the configured threshold
- Matching prompt version
- Same requested model, including `"auto"` versus an explicit catalogue name
- Same response format

Streaming and tool-call requests skip the cache. Cache lookup failures fall through to the provider. Hit rate is exposed on the dashboard.

## Guardrails

PII patterns for phone, email, Aadhaar, and PAN are redacted before the provider call and before log or trace persistence. Devanagari digits fold to ASCII first so Hindi numerals match the same patterns.

Blocked topics are a per-team policy. A match returns HTTP 403 `content_blocked`.

When the client sends a JSON Schema `response_format`, the gateway parses and validates the model output. One automatic repair retry asks the same model to return schema-valid JSON.

## Prompt registry and evals

Prompts are versioned per team. Runtime requests may pass a Tomato prompt slug; the gateway interpolates variables and uses the promoted version. Promotion is a registry write, not a deploy.

Eval runs compare prompt v1 versus v2 across two models on accuracy, latency, and cost. The API enqueues the job and returns `202`. The worker calls providers, writes comparison rows, and streams progress. Eval spend stays off the live team RPM and budget path.

## Observability

Each completed request publishes `tomato.gateway.request.completed` to Redis Streams. The worker writes `request_traces` and usage. The admin dashboard reads:

- Request count, success, errors, tokens, INR spend
- p50 and p95 latency
- Error rate
- Cache hit rate
- Spend by team
- Per-request traces: provider, model, tokens, cost, latency, cache hit, fallback

If the worker is down, completions still succeed. Traces appear after the worker catches up.

## Refund agent

`apps/refund-api` is the reference application. It keeps conversation state, exposes tools `get_order_details`, `check_refund_eligibility`, and `initiate_refund` against an in-memory orders database, and sends every model call to `POST /v1/chat/completions` with a team key. Gateway traces for those calls appear in the admin Traces page.

## Control plane

Admin UI and `/api/v1/tomato/*` manage teams, hashed API keys, routing policy, RPM, INR budget, token budget, blocked topics, cache and shadow flags, prompts, eval datasets, and eval runs. Writes are gated by `TOMATO_ADMIN_MUTATIONS_ENABLED`.

Eval test hooks stay off unless `TOMATO_EVAL_HOOKS` is on.

## MCP

`POST /mcp` is a read-only JSON-RPC surface over spend and health. Tools: `top_spending_team`, `spend_by_team`, `gateway_health`.

## Scale

At 10x traffic the first limits are provider quotas and gateway concurrency. Redis RPM and budget counters are the next bottleneck. The trace worker and Postgres trace inserts saturate after that. Semantic cache reduces provider load for repeated non-tool prompts. Horizontal gateway replicas share Redis circuit and limit state; the in-process catalogue cache stays bounded.

## Data stores

| Store | Contents |
|---|---|
| Postgres | Teams, hashed keys, catalogue, routing, guardrails, prompts, evals, semantic cache, traces, usage, shadow comparisons |
| Redis | RPM windows, budget reservations, token counters, circuit breakers, provider quotas, streams |
| Provider APIs | Gemini chat + embeddings, Groq chat |

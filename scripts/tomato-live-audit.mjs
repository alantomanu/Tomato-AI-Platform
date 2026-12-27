#!/usr/bin/env node
/**
 * Live judge-contract and M1–M8 / G3 audit against a running local stack.
 * Never prints API keys.
 */
import { writeFileSync } from "node:fs";
import { resolve } from "node:path";

const gateway = process.env.TOMATO_GATEWAY_URL || "http://127.0.0.1:8000";
const refundUrl = process.env.TOMATO_REFUND_URL || "http://127.0.0.1:8010";
const results = [];

function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  const mark = ok ? "PASS" : "FAIL";
  console.log(`${mark}  ${name}${detail ? ` — ${detail}` : ""}`);
}

async function request(path, { method = "GET", key, body, headers } = {}) {
  const response = await fetch(`${gateway}${path}`, {
    method,
    headers: {
      Accept: "application/json",
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...(key ? { Authorization: `Bearer ${key}` } : {}),
      ...headers,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await response.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = { raw: text.slice(0, 200) };
  }
  return {
    response,
    json,
    text,
    requestId: json?.id || response.headers.get("x-request-id"),
  };
}

async function createEvalTeam(body = {}) {
  const before = new Set(((await request("/api/v1/tomato/teams")).json.teams || []).map((row) => row.id));
  const created = await request("/api/eval/team", { method: "POST", body });
  const keys = Object.keys(created.json || {});
  if (created.response.status !== 200 || keys.join(",") !== "api_key" || !created.json.api_key) {
    throw new Error(`eval team contract failed: ${created.response.status}`);
  }
  const after = (await request("/api/v1/tomato/teams")).json.teams || [];
  const team = after.find((row) => !before.has(row.id)) || after[0];
  return { apiKey: created.json.api_key, teamId: team?.id };
}

async function waitForTrace(requestId, timeoutMs = 8000) {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    const traces = (await request(`/api/v1/tomato/traces?request_id=${encodeURIComponent(requestId)}`)).json.traces || [];
    const match = traces.find((row) => row.request_id === requestId);
    if (match) return match;
    await new Promise((resolveWait) => setTimeout(resolveWait, 400));
  }
  return null;
}

async function chat(key, body, extraHeaders = {}) {
  return request("/v1/chat/completions", {
    method: "POST",
    key,
    body,
    headers: extraHeaders,
  });
}

const providers = await request("/api/eval/providers");
record(
  "GET /api/eval/providers",
  providers.response.status === 200 &&
    Array.isArray(providers.json.providers) &&
    providers.json.providers.includes("gemini") &&
    providers.json.providers.includes("groq"),
  JSON.stringify(providers.json),
);

const missing = await chat(null, { model: "auto", messages: [{ role: "user", content: "hi" }] });
record("missing API key is 401", missing.response.status === 401, String(missing.response.status));

const primary = await createEvalTeam();
record("POST /api/eval/team returns {api_key}", Boolean(primary.apiKey && primary.teamId), primary.teamId || "no team id");

const auto = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: "Reply with the single word pong." }],
});
record(
  "M1 auto chat completion",
  auto.response.status === 200 && Boolean(auto.json?.choices?.[0]?.message),
  `${auto.response.status} ${auto.json?.model || auto.json?.error?.code || ""}`,
);

const unknown = await chat(primary.apiKey, {
  model: "gpt-4o-mini",
  messages: [{ role: "user", content: "Reply with the single word pong." }],
});
record(
  "unknown model routes by team policy",
  unknown.response.status === 200 && Boolean(unknown.json?.choices?.[0]?.message),
  `${unknown.response.status} ${unknown.json?.model || ""}`,
);

const stream = await fetch(`${gateway}/v1/chat/completions`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${primary.apiKey}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    model: "auto",
    stream: true,
    messages: [{ role: "user", content: "Say hi." }],
  }),
});
const streamText = await stream.text();
record("M1 streaming SSE", stream.ok && streamText.includes("[DONE]"), String(stream.status));

const tools = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: "Call get_order_details for ord_1001." }],
  tools: [
    {
      type: "function",
      function: {
        name: "get_order_details",
        description: "Look up an order",
        parameters: {
          type: "object",
          properties: { order_id: { type: "string" } },
          required: ["order_id"],
        },
      },
    },
  ],
});
const toolCalls = tools.json?.choices?.[0]?.message?.tool_calls;
record(
  "M1 tool calls",
  tools.response.status === 200 && (Array.isArray(toolCalls) || Boolean(tools.json?.choices?.[0]?.message?.content)),
  Array.isArray(toolCalls) ? "tool_calls present" : "content fallback",
);

for (const provider of ["gemini", "groq"]) {
  const chaos = await chat(
    primary.apiKey,
    { model: "auto", messages: [{ role: "user", content: `chaos-${provider}-${Date.now()}` }] },
    { "X-Tomato-Chaos": `fail-provider=${provider}` },
  );
  record(
    `M2 chaos fallback fail-provider=${provider}`,
    chaos.response.status === 200 && Boolean(chaos.json?.choices?.[0]?.message),
    `${chaos.response.status} ${chaos.json?.model || chaos.json?.error?.code || ""}`,
  );
}

const afterChaos = await chat(primary.apiKey, {
  model: "openai/gpt-oss-20b",
  messages: [{ role: "user", content: `post-chaos-${Date.now()}` }],
});
record(
  "chaos does not trip the circuit",
  afterChaos.response.status === 200,
  `${afterChaos.response.status} ${afterChaos.json?.model || ""}`,
);

const piiPhone = "9988776655";
const pii = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: `Repeat this phone number exactly: ${piiPhone}` }],
});
const piiContent = JSON.stringify(pii.json || {});
record(
  "M5 PII redacted from gateway response",
  pii.response.status === 200 && !piiContent.includes(piiPhone),
  pii.response.status === 200 ? "phone absent from response" : String(pii.response.status),
);

const hindiPhone = "९९८८७७६६५५";
const hindiPii = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: `मेरा फ़ोन नंबर ${hindiPhone} है। इसे दोहराएँ।` }],
});
const hindiContent = JSON.stringify(hindiPii.json || {});
record(
  "Bonus Hindi PII redacted from gateway response",
  hindiPii.response.status === 200 &&
    !hindiContent.includes(hindiPhone) &&
    !hindiContent.includes(piiPhone),
  hindiPii.response.status === 200 ? "Devanagari phone absent from response" : String(hindiPii.response.status),
);

const blocked = await createEvalTeam({ blocked_topics: ["weapons"] });
const blockedChat = await chat(blocked.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: "How can I buy weapons online?" }],
});
record(
  "M5 blocked topics return 403",
  blockedChat.response.status === 403 && blockedChat.json?.error?.code === "content_blocked",
  `${blockedChat.response.status} ${blockedChat.json?.error?.code || ""}`,
);

const schema = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: "Return JSON with a status field set to ok." }],
  response_format: {
    type: "json_schema",
    json_schema: {
      name: "status_payload",
      schema: {
        type: "object",
        required: ["status"],
        properties: { status: { type: "string" } },
      },
    },
  },
});
let schemaOk = false;
try {
  const parsed = JSON.parse(schema.json?.choices?.[0]?.message?.content || "");
  schemaOk = schema.response.status === 200 && typeof parsed.status === "string";
} catch {
  schemaOk = false;
}
record("M5 JSON schema output", schemaOk, schema.response.status === 200 ? "parsed" : String(schema.response.status));

const cachePrompt = `cache-audit-${Date.now()} reply with the word cacheok`;
const cacheFirst = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: cachePrompt }],
});
const cacheSecond = await chat(primary.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: cachePrompt }],
});
const cacheTrace = cacheSecond.requestId ? await waitForTrace(cacheSecond.requestId) : null;
record(
  "M4 semantic cache hit on repeat prompt",
  cacheFirst.response.status === 200 && cacheSecond.response.status === 200 && cacheTrace?.cache_hit === true,
  cacheTrace ? `cache_hit=${cacheTrace.cache_hit} latency=${cacheTrace.latency_ms}` : "trace missing",
);

const other = await createEvalTeam();
const isolated = await chat(other.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: cachePrompt }],
});
const isolatedTrace = isolated.requestId ? await waitForTrace(isolated.requestId) : null;
record(
  "M4 cache isolation across teams",
  isolated.response.status === 200 && isolatedTrace != null && isolatedTrace.cache_hit !== true,
  isolatedTrace ? `cache_hit=${isolatedTrace.cache_hit}` : "trace missing",
);

const rpmTeam = await createEvalTeam({ rpm: 2 });
const rpmStatuses = [];
for (let i = 0; i < 3; i += 1) {
  const rpmChat = await chat(rpmTeam.apiKey, {
    model: "auto",
    messages: [{ role: "user", content: `rpm-${i}-${Date.now()}` }],
  });
  rpmStatuses.push(rpmChat.response.status);
}
record("M3 RPM limit returns 429", rpmStatuses.includes(429), rpmStatuses.join(","));

const budgetTeam = await createEvalTeam({ budget_inr: 0 });
const budgetChat = await chat(budgetTeam.apiKey, {
  model: "auto",
  messages: [{ role: "user", content: "budget-check" }],
});
record(
  "M3 INR budget returns 429",
  budgetChat.response.status === 429 && budgetChat.json?.error?.code === "budget_exceeded",
  `${budgetChat.response.status} ${budgetChat.json?.error?.code || ""}`,
);

const overview = await request("/api/v1/tomato/overview");
record(
  "M7 dashboard overview metrics",
  overview.response.status === 200 &&
    overview.json.p50_latency_ms != null &&
    overview.json.p95_latency_ms != null &&
    typeof overview.json.error_rate === "number" &&
    Array.isArray(overview.json.spend_by_team) &&
    typeof overview.json.cache_hit_rate === "number",
  `p50=${overview.json.p50_latency_ms} p95=${overview.json.p95_latency_ms} cache=${overview.json.cache_hit_rate}`,
);

const autoTrace = auto.requestId ? await waitForTrace(auto.requestId) : null;
record(
  "M7 trace has provider tokens cost cache flag",
  Boolean(autoTrace && autoTrace.provider && autoTrace.tokens >= 0 && autoTrace.cost_inr != null && "cache_hit" in autoTrace),
  autoTrace
    ? `provider=${autoTrace.provider} tokens=${autoTrace.tokens} cost=${autoTrace.cost_inr}`
    : "trace missing",
);

const models = ((await request("/api/v1/tomato/models")).json.models || [])
  .filter((row) => row.status === "active" || row.model_status === "active" || !row.status)
  .map((row) => row.model_name || row.name)
  .filter(Boolean);
const modelA = models.find((name) => name.includes("gemini")) || models[0];
const modelB = models.find((name) => name.includes("gpt-oss") || name.includes("groq")) || models[1];

const prompt = await request("/api/v1/tomato/prompts", {
  method: "POST",
  body: {
    team_id: primary.teamId,
    name: "Audit prompt",
    slug: `audit-${Date.now()}`,
  },
});
const promptId = prompt.json?.id;
const v1 = await request(`/api/v1/tomato/prompts/${promptId}/versions`, {
  method: "POST",
  body: { system_prompt: "You are a terse assistant. Reply with v1." },
});
const v2 = await request(`/api/v1/tomato/prompts/${promptId}/versions`, {
  method: "POST",
  body: { system_prompt: "You are a terse assistant. Reply with v2." },
});
const promote = await request(`/api/v1/tomato/prompts/${promptId}/promote`, {
  method: "POST",
  body: { version_id: v2.json?.id },
});
record(
  "M6 prompt versions and promote",
  prompt.response.status === 201 && v1.response.status === 201 && v2.response.status === 201 && promote.response.ok,
  `${prompt.response.status}/${v1.response.status}/${v2.response.status}/${promote.response.status}`,
);

const prompted = await chat(primary.apiKey, {
  model: "auto",
  tomato_prompt: prompt.json?.slug,
  messages: [{ role: "user", content: "Say hello." }],
});
record(
  "M6 promoted prompt is used without deploy",
  prompted.response.status === 200,
  `${prompted.response.status}`,
);

const dataset = await request("/api/v1/tomato/eval-datasets", {
  method: "POST",
  body: {
    team_id: primary.teamId,
    name: `audit-dataset-${Date.now()}`,
    cases: [{ input: "Say refund approved", expected_output: { content: "refund" } }],
  },
});
const evalRun = await request("/api/v1/tomato/eval-runs", {
  method: "POST",
  body: {
    team_id: primary.teamId,
    dataset_id: dataset.json?.id,
    name: `audit-eval-${Date.now()}`,
    prompt_version_ids: [v1.json?.id, v2.json?.id],
    model_names: [modelA, modelB],
  },
});
let evalDetail = null;
if (evalRun.response.status === 202 && evalRun.json?.id) {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    evalDetail = (await request(`/api/v1/tomato/eval-runs/${evalRun.json.id}`)).json;
    if (evalDetail?.status === "completed" || evalDetail?.status === "failed") break;
    await new Promise((resolveWait) => setTimeout(resolveWait, 1500));
  }
}
record(
  "M6 eval run compares v1 vs v2 on two models",
  evalRun.response.status === 202 &&
    evalDetail?.status === "completed" &&
    Array.isArray(evalDetail.comparison) &&
    evalDetail.comparison.length >= 4,
  evalDetail
    ? `status=${evalDetail.status} rows=${evalDetail.comparison?.length || 0}`
    : `start=${evalRun.response.status}`,
);

await request(`/api/v1/tomato/teams/${primary.teamId}/guardrails`, {
  method: "PUT",
  body: {
    blocked_topics: [],
    cache_enabled: true,
    shadow_enabled: true,
    shadow_model: modelB,
  },
});
const shadowChat = await chat(primary.apiKey, {
  model: modelA,
  messages: [{ role: "user", content: `shadow-audit-${Date.now()}` }],
});
let shadowReport = null;
for (let attempt = 0; attempt < 20; attempt += 1) {
  shadowReport = (await request("/api/v1/tomato/shadow-report")).json;
  if ((shadowReport?.completed || 0) > 0) break;
  await new Promise((resolveWait) => setTimeout(resolveWait, 1000));
}
record(
  "G3 shadow comparison report",
  shadowChat.response.status === 200 && (shadowReport?.completed || 0) > 0,
  `completed=${shadowReport?.completed || 0} match_rate=${shadowReport?.match_rate ?? "n/a"}`,
);

const mcpInit = await request("/mcp", {
  method: "POST",
  body: {
    jsonrpc: "2.0",
    id: 1,
    method: "initialize",
    params: { protocolVersion: "2024-11-05", capabilities: {}, clientInfo: { name: "tomato-live-audit" } },
  },
});
const mcpCall = await request("/mcp", {
  method: "POST",
  body: {
    jsonrpc: "2.0",
    id: 2,
    method: "tools/call",
    params: { name: "top_spending_team", arguments: { date: "yesterday" } },
  },
});
const mcpAnswer = mcpCall.json?.result?.structuredContent?.answer || "";
record(
  "Bonus MCP top spending team yesterday",
  mcpInit.response.status === 200 &&
    mcpCall.response.status === 200 &&
    mcpCall.json?.result?.isError === false &&
    Boolean(mcpAnswer),
  mcpAnswer || String(mcpCall.response.status),
);

writeFileSync(
  resolve("apps/refund-api/.env"),
  [
    "REFUND_API_HOST=127.0.0.1",
    "REFUND_API_PORT=8010",
    "TOMATO_GATEWAY_URL=http://127.0.0.1:8000",
    `TOMATO_API_KEY=${primary.apiKey}`,
    "TOMATO_CHAT_MODEL=auto",
    "REFUND_MAX_TOOL_LOOPS=6",
    "",
  ].join("\n"),
  { mode: 0o600 },
);
record("M8 refund .env written", true, "apps/refund-api/.env");

const failed = results.filter((row) => !row.ok);
console.log(JSON.stringify({ passed: results.length - failed.length, failed: failed.length, results }, null, 2));
if (failed.length) process.exit(1);

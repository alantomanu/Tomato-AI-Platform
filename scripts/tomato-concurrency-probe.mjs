#!/usr/bin/env node
const gateway = process.env.TOMATO_GATEWAY_URL || "http://127.0.0.1:8001";
const created = await fetch(`${gateway}/api/eval/team`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: "{}",
});
const team = await created.json();
if (!team.api_key) {
  console.error("eval team failed");
  process.exit(1);
}

function percentile(values, p) {
  const sorted = [...values].sort((a, b) => a - b);
  const index = Math.min(sorted.length - 1, Math.round((p / 100) * (sorted.length - 1)));
  return sorted[index];
}

async function one() {
  const started = performance.now();
  const response = await fetch(`${gateway}/v1/chat/completions`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${team.api_key}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model: "auto",
      stream: true,
      messages: [{ role: "user", content: "ping" }],
    }),
  });
  const text = await response.text();
  return { ok: response.ok && text.includes("[DONE]"), ms: performance.now() - started };
}

await one();
for (const concurrency of [1, 5, 10, 20, 50]) {
  const results = await Promise.all(Array.from({ length: concurrency }, () => one()));
  const latencies = results.filter((row) => row.ok).map((row) => row.ms);
  console.log(
    JSON.stringify({
      concurrency,
      success: latencies.length,
      p50_ms: Number(percentile(latencies, 50).toFixed(1)),
      p95_ms: Number(percentile(latencies, 95).toFixed(1)),
    }),
  );
}

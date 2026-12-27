#!/usr/bin/env node
/**
 * G2: 50 concurrent streams. Point TOMATO_GATEWAY_URL at a fake-provider
 * gateway (TOMATO_USE_FAKE_PROVIDERS=1) so provider time is excluded.
 */
const gateway = process.env.TOMATO_GATEWAY_URL || "http://127.0.0.1:8000";
const apiKey = process.env.TOMATO_API_KEY;
const concurrency = Number(process.env.TOMATO_LOAD_CONCURRENCY || 50);

if (!apiKey) {
  console.error("TOMATO_API_KEY is required");
  process.exit(1);
}

function percentile(values, p) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const index = Math.min(sorted.length - 1, Math.round((p / 100) * (sorted.length - 1)));
  return sorted[index];
}

async function oneStream() {
  const started = performance.now();
  const response = await fetch(`${gateway}/v1/chat/completions`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model: "auto",
      stream: true,
      messages: [{ role: "user", content: "ping" }],
    }),
  });
  const text = await response.text();
  return {
    ok: response.ok && text.includes("[DONE]"),
    latencyMs: performance.now() - started,
  };
}

await Promise.all(Array.from({ length: concurrency }, () => oneStream()));
const results = await Promise.all(Array.from({ length: concurrency }, () => oneStream()));
const latencies = results.filter((row) => row.ok).map((row) => row.latencyMs);
const report = {
  concurrency,
  success: latencies.length,
  failed: results.length - latencies.length,
  p50_ms: percentile(latencies, 50),
  p95_ms: percentile(latencies, 95),
  overhead_target_p95_ms: 50,
  provider_time_excluded: process.env.TOMATO_USE_FAKE_PROVIDERS === "1",
};
console.log(JSON.stringify(report, null, 2));
if (report.failed) process.exit(1);

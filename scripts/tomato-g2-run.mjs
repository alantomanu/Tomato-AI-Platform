#!/usr/bin/env node
/**
 * Issue a local eval key and run the 50-stream G2 load test.
 * Never prints the API key.
 */
import { spawn } from "node:child_process";

const gateway = process.env.TOMATO_GATEWAY_URL || "http://127.0.0.1:8001";
const created = await fetch(`${gateway}/api/eval/team`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ rpm: 1000 }),
});
const payload = await created.json();
if (!created.ok || !payload.api_key) {
  console.error("Could not create eval team for load test");
  process.exit(1);
}

const child = spawn(process.execPath, ["scripts/tomato-load-test.mjs"], {
  stdio: "inherit",
  env: {
    ...process.env,
    TOMATO_GATEWAY_URL: gateway,
    TOMATO_API_KEY: payload.api_key,
    TOMATO_USE_FAKE_PROVIDERS: "1",
    TOMATO_LOAD_CONCURRENCY: process.env.TOMATO_LOAD_CONCURRENCY || "50",
  },
});
child.on("exit", (code) => process.exit(code ?? 1));

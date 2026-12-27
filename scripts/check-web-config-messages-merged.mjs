#!/usr/bin/env node
/**
 * Fail if messages/parts/en are out of sync with committed en.json.
 * Does not write files.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const messagesRoot = path.join(repoRoot, "packages/web-config/messages");

function mergeParts(locale) {
  const partsDir = path.join(messagesRoot, "parts", locale);
  if (!fs.existsSync(partsDir)) {
    return null;
  }
  const merged = {};
  const files = fs.readdirSync(partsDir).filter((n) => n.endsWith(".json")).sort();
  for (const name of files) {
    const chunk = JSON.parse(fs.readFileSync(path.join(partsDir, name), "utf8"));
    for (const [key, value] of Object.entries(chunk)) {
      if (key in merged) {
        throw new Error(`${locale}/${name}: duplicate namespace "${key}"`);
      }
      merged[key] = value;
    }
  }
  return merged;
}

function stableJson(obj) {
  return `${JSON.stringify(obj)}\n`;
}

const locale = "en";
const partsDir = path.join(messagesRoot, "parts", locale);
if (!fs.existsSync(partsDir)) {
  process.exit(0);
}

const expected = mergeParts(locale);
const actualPath = path.join(messagesRoot, `${locale}.json`);
const actual = JSON.parse(fs.readFileSync(actualPath, "utf8"));
if (stableJson(expected) !== stableJson(actual)) {
  console.error(
    `${locale}.json is stale — run: node scripts/merge-web-config-messages.mjs`,
  );
  process.exit(1);
}

process.exit(0);

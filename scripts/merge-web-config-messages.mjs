#!/usr/bin/env node
/**
 * Merge packages/web-config/messages/parts/{locale}/*.json into messages/{locale}.json.
 * Run after editing part files: node scripts/merge-web-config-messages.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const messagesRoot = path.join(repoRoot, "packages/web-config/messages");

function mergeLocale(locale) {
  const partsDir = path.join(messagesRoot, "parts", locale);
  if (!fs.existsSync(partsDir)) {
    throw new Error(`Missing parts directory: ${partsDir}`);
  }
  const merged = {};
  const files = fs
    .readdirSync(partsDir)
    .filter((name) => name.endsWith(".json"))
    .sort();
  for (const name of files) {
    const chunk = JSON.parse(fs.readFileSync(path.join(partsDir, name), "utf8"));
    for (const [key, value] of Object.entries(chunk)) {
      if (key in merged) {
        throw new Error(`${locale}/${name}: duplicate top-level namespace "${key}"`);
      }
      merged[key] = value;
    }
  }
  const outPath = path.join(messagesRoot, `${locale}.json`);
  fs.writeFileSync(outPath, `${JSON.stringify(merged, null, 2)}\n`, "utf8");
  console.log(`Wrote ${outPath} (${files.length} parts)`);
}

mergeLocale("en");

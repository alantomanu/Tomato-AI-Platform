#!/usr/bin/env node
/**
 * Validate packages/web-config/messages/en.json: exists, valid JSON, namespaces,
 * and matches merge of parts/en/*.json.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const messagesRoot = path.join(repoRoot, "packages/web-config/messages");

function mergeParts(locale) {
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
  return { merged, fileCount: files.length };
}

function loadEnJson() {
  const filePath = path.join(messagesRoot, "en.json");
  if (!fs.existsSync(filePath)) {
    throw new Error(`Missing ${filePath}. Run: node scripts/merge-web-config-messages.mjs`);
  }
  let parsed;
  try {
    parsed = JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch (err) {
    throw new Error(`Invalid JSON in ${filePath}: ${err.message}`);
  }
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(`${filePath} must be a JSON object with top-level namespaces`);
  }
  for (const [key, value] of Object.entries(parsed)) {
    if (value === null || typeof value !== "object" || Array.isArray(value)) {
      throw new Error(`${filePath}: namespace "${key}" must be a JSON object`);
    }
  }
  return parsed;
}

function stableJson(obj) {
  return `${JSON.stringify(obj)}\n`;
}

const en = loadEnJson();
const { merged: fromParts, fileCount } = mergeParts("en");

if (stableJson(fromParts) !== stableJson(en)) {
  console.error(
    "en.json is out of sync with messages/parts/en — run: node scripts/merge-web-config-messages.mjs",
  );
  process.exit(1);
}

const namespaceCount = Object.keys(en).length;
console.log(
  `OK: en.json valid (${namespaceCount} namespaces, ${fileCount} parts merged).`,
);

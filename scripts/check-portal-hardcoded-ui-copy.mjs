#!/usr/bin/env node
/**
 * Strict Rule 32 guard: fail if portal TSX contains obvious hardcoded user-facing English.
 * Usage: node scripts/check-portal-hardcoded-ui-copy.mjs [admin-web]
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const app = process.argv[2] ?? "admin-web";
const srcRoot = path.join(repoRoot, "apps", app, "src");

const PATTERNS = [
  { name: "placeholder", re: /placeholder="[A-Za-z]/ },
  { name: "title-attr", re: /title="[A-Za-z]/ },
  { name: "description-attr", re: /description="[A-Za-z]/ },
  { name: "aria-label", re: /aria-label="[A-Za-z]/ },
  { name: "submittingLabel-string", re: /submittingLabel="/ },
  { name: "confirmLabel-capital", re: /confirmLabel="[A-Z]/ },
  { name: "jsx-common-cta", re: />(Loading|Save|Cancel|Delete|Submit|Back|Settings|Dashboard|Error)[^<{]*</ },
  { name: "ternary-english", re: /\?\s*"[A-Z][a-z]/ },
  {
    name: "colon-english-cta",
    re: /:\s*"(Save|Cancel|Delete|Submit|Generate|Regenerate|Finalize|Publish|Loading|Preparing|Creating|Refreshing)[^"]*"/,
  },
];

function walk(dir, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else if (
      e.name.endsWith(".tsx") &&
      !e.name.includes(".test.") &&
      !e.name.includes(".stories.")
    ) {
      out.push(p);
    }
  }
  return out;
}

let failures = 0;
for (const file of walk(srcRoot)) {
  const rel = path.relative(repoRoot, file);
  const lines = fs.readFileSync(file, "utf8").split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.includes("// i18n-ignore")) continue;
    for (const { name, re } of PATTERNS) {
      if (re.test(line)) {
        console.error(`${rel}:${i + 1} [${name}] ${line.trim().slice(0, 100)}`);
        failures += 1;
        break;
      }
    }
  }
}

if (failures > 0) {
  console.error(`\n${failures} Rule 32 violation(s) in ${app}. Use next-intl keys.`);
  process.exit(1);
}
console.log(`OK: no obvious hardcoded UI copy in ${app}`);

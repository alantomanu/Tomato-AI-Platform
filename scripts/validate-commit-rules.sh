#!/usr/bin/env bash
# Pre-commit rule validation with incremental checkpoint (rules 11, 12, 13, 16, 17, 19, 20, 22, 24, 30, 31, 32, 33, 34, 40, 42).
# Usage:
#   scripts/validate-commit-rules.sh           # incremental on changed paths; full if no checkpoint
#   scripts/validate-commit-rules.sh --full    # force full repository scan
#   scripts/validate-commit-rules.sh --staged-only
#
# Exit 0 only when all checks pass; updates checkpoint on success.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

FORCE_FULL=0
STAGED_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --full) FORCE_FULL=1 ;;
    --staged-only) STAGED_ONLY=1 ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    *)
      echo "error: unknown argument: $arg" >&2
      exit 2
      ;;
  esac
done

CHECKPOINT_DIR="${ROOT}/var/validation-checkpoints"
mkdir -p "$CHECKPOINT_DIR"

branch="$(git branch --show-current 2>/dev/null || echo "detached")"
safe_branch="$(echo "$branch" | tr '/:' '__')"
CHECKPOINT_FILE="${CHECKPOINT_DIR}/validation-${safe_branch}.json"

# ripgrep is preferred; grep -E is used when rg is not on PATH (common in minimal CI shells).
search_file() {
  local pattern="$1"
  local file="$2"
  if command -v rg >/dev/null 2>&1; then
    rg -n --no-heading "$pattern" "$file" 2>/dev/null || true
  else
    grep -nE "$pattern" "$file" 2>/dev/null || true
  fi
}

search_file_quiet() {
  local pattern="$1"
  local file="$2"
  if command -v rg >/dev/null 2>&1; then
    rg -q "$pattern" "$file" 2>/dev/null
    return $?
  fi
  grep -qE "$pattern" "$file" 2>/dev/null
}

is_source_file() {
  local f="$1"
  case "$f" in
    *.py|*.ts|*.tsx|*.js|*.jsx) ;;
    *) return 1 ;;
  esac
  case "$f" in
    node_modules/*|dist/*|build/*|.next/*|coverage/*|htmlcov/*|__pycache__/*) return 1 ;;
  esac
  return 0
}

file_hash() {
  local f="$1"
  if [[ -f "$f" ]]; then
    git hash-object "$f" 2>/dev/null || shasum -a 256 "$f" | awk '{print $1}'
  else
    echo "missing"
  fi
}

collect_full_scan_files() {
  local f
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    is_source_file "$f" || continue
    [[ -f "$f" ]] || continue
    printf '%s\n' "$f"
  done < <(git ls-files 'apps' 'packages' 2>/dev/null || true) | sort -u
}

collect_changed_files() {
  local files=()
  if [[ "$STAGED_ONLY" -eq 1 ]]; then
    while IFS= read -r f; do
      [[ -n "$f" ]] && files+=("$f")
    done < <(git diff --cached --name-only --diff-filter=ACMR 2>/dev/null || true)
  else
    while IFS= read -r f; do
      [[ -n "$f" ]] && files+=("$f")
    done < <(git diff --name-only --diff-filter=ACMR 2>/dev/null || true)
    while IFS= read -r f; do
      [[ -n "$f" ]] && files+=("$f")
    done < <(git diff --cached --name-only --diff-filter=ACMR 2>/dev/null || true)
  fi
  local out=()
  local f
  for f in "${files[@]}"; do
    is_source_file "$f" || continue
    out+=("$f")
  done
  if [[ ${#out[@]} -eq 0 ]]; then
    return 0
  fi
  printf '%s\n' "${out[@]}" | sort -u
}

checkpoint_has_file() {
  local path="$1"
  local hash="$2"
  [[ -f "$CHECKPOINT_FILE" ]] || return 1
  [[ "$(python3 - "$CHECKPOINT_FILE" "$path" "$hash" <<'PY'
import json, sys
path, want = sys.argv[2], sys.argv[3]
with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)
files = data.get("files", {})
sys.stdout.write("yes" if files.get(path) == want else "no")
PY
)" == "yes" ]]
}

write_checkpoint() {
  local -a validated_paths=("$@")
  python3 - "$CHECKPOINT_FILE" "$branch" "${validated_paths[@]}" <<'PY'
import json, subprocess, sys
from datetime import datetime, timezone

out_path = sys.argv[1]
branch = sys.argv[2]
paths = sys.argv[3:]

files = {}
for p in paths:
    try:
        h = subprocess.check_output(["git", "hash-object", p], text=True).strip()
    except subprocess.CalledProcessError:
        continue
    files[p] = h

payload = {
    "branch": branch,
    "updated_at": datetime.now(timezone.utc).isoformat(),
    "full_scan_completed": True,
    "files": files,
}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(payload, f, indent=2)
    f.write("\n")
PY
}

merge_checkpoint_files() {
  local -a new_paths=("$@")
  if [[ ! -f "$CHECKPOINT_FILE" ]]; then
    write_checkpoint "${new_paths[@]}"
    return
  fi
  python3 - "$CHECKPOINT_FILE" "$branch" "${new_paths[@]}" <<'PY'
import json, subprocess, sys
from datetime import datetime, timezone

out_path, branch = sys.argv[1], sys.argv[2]
paths = sys.argv[3:]

data = {}
if __import__("pathlib").Path(out_path).is_file():
    with open(out_path, encoding="utf-8") as f:
        data = json.load(f)

files = data.get("files", {})
for p in paths:
    try:
        h = subprocess.check_output(["git", "hash-object", p], text=True).strip()
    except subprocess.CalledProcessError:
        continue
    files[p] = h

data.update({
    "branch": branch,
    "updated_at": datetime.now(timezone.utc).isoformat(),
    "full_scan_completed": data.get("full_scan_completed", True),
    "files": files,
})
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
PY
}

FAIL=0
warn() { echo "WARN: $*" >&2; }
fail() { echo "FAIL: $*" >&2; FAIL=1; }

echo "=== Rule validation (branch: ${branch}) ==="

# --- Rule files must exist (full / first run) ---
REQUIRED_RULES=(
  ".cursor/rules/00-pre-code-strategy.mdc"
  ".cursor/rules/12-secrets-pre-commit-and-env-examples.mdc"
  ".cursor/rules/22-owasp-top-10.mdc"
  ".cursor/rules/24-secure-code-gate.mdc"
  ".cursor/rules/42-pre-commit-build-validation.mdc"
)
for r in "${REQUIRED_RULES[@]}"; do
  [[ -f "$r" ]] || fail "Missing required rule file: $r"
done

# --- Block staging secrets files (allow *.env.example placeholders per rule 12) ---
while IFS= read -r f; do
  [[ -z "$f" ]] && continue
  case "$f" in
    *.env.example|*/.env.example|*.example|*/*.example)
      # Placeholder templates (e.g. .env.example, .env.evals.example) are allowed per rule 12.
      ;;
    .env|.env.*|*/.env|*/.env.*)
      fail "Refusing to commit env file with secrets: $f (rule 12)"
      ;;
  esac
done < <(git diff --cached --name-only 2>/dev/null || true)

# --- Build file list ---
declare -a TO_VALIDATE=()
if [[ "$FORCE_FULL" -eq 1 ]]; then
  echo "Mode: FULL scan (--full)."
  while IFS= read -r f; do
    TO_VALIDATE+=("$f")
  done < <(collect_full_scan_files)
elif [[ "$STAGED_ONLY" -eq 1 ]]; then
  echo "Mode: STAGED (checkpoint: ${CHECKPOINT_FILE:-none})."
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    if [[ -f "$CHECKPOINT_FILE" ]]; then
      h="$(file_hash "$f")"
      if checkpoint_has_file "$f" "$h"; then
        continue
      fi
    fi
    TO_VALIDATE+=("$f")
  done < <(collect_changed_files)
elif [[ ! -f "$CHECKPOINT_FILE" ]]; then
  echo "Mode: CHANGED files (no checkpoint yet)."
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    TO_VALIDATE+=("$f")
  done < <(collect_changed_files)
else
  echo "Mode: INCREMENTAL (checkpoint: ${CHECKPOINT_FILE})."
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    h="$(file_hash "$f")"
    if checkpoint_has_file "$f" "$h"; then
      continue
    fi
    TO_VALIDATE+=("$f")
  done < <(collect_changed_files)
fi

if [[ ${#TO_VALIDATE[@]} -eq 0 ]]; then
  echo "No files need validation (checkpoint up to date for changes)."
  exit 0
fi

echo "Validating ${#TO_VALIDATE[@]} file(s)..."

# --- Rule 12: secrets in content ---
SECRET_PATTERN='sk-[a-zA-Z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[a-zA-Z0-9]{36}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY'
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    */tests/*|*_test.py|test_*.py) continue ;;
  esac
  if search_file "$SECRET_PATTERN" "$f" | grep -q .; then
    fail "Potential secret in $f (rule 12)"
  fi
done

# --- Rule 16: native dialogs in product apps ---
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    apps/admin-web/*|apps/client-web/*)
      if search_file 'window\.(confirm|alert|prompt)\s*\(' "$f" | grep -q .; then
        fail "Native dialog in product UI: $f (rule 16)"
      fi
      ;;
  esac
done

THEME_ALLOWLIST="${ROOT}/scripts/theme-token-allowlist.txt"
is_theme_allowlisted() {
  local rel="$1"
  [[ -f "$THEME_ALLOWLIST" ]] && grep -qxF "$rel" "$THEME_ALLOWLIST" 2>/dev/null
}

# --- Rules 11/17/30: theme tokens in portal TSX (changed files only) ---
THEME_PATTERNS=(
  'bg-\[#|text-\[#|border-\[#'
  'style=\{\{[^}]*(color|background|backgroundColor)'
  '\b(bg|text|border|ring|fill|stroke)-(slate|gray|zinc|neutral|stone|blue|indigo|violet|purple|fuchsia|pink|rose|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky)-[0-9]{2,3}'
)
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    apps/admin-web/*.tsx|apps/admin-web/*.jsx|apps/client-web/*.tsx|apps/client-web/*.jsx) ;;
    *) continue ;;
  esac
  case "$f" in
    *.test.tsx|*.test.jsx|*.stories.tsx) continue ;;
  esac
  is_theme_allowlisted "$f" && continue
  for pat in "${THEME_PATTERNS[@]}"; do
    if search_file "$pat" "$f" | grep -q .; then
      fail "Non-token styling in $f — use semantic classes from @fsdp/design-tokens (rules 11, 17, 30)"
    fi
  done
done

# --- Rule 19: raw console logging in product apps (fail closed) ---
CONSOLE_REDACT='sanitizeStructuredLogPayload|redactSecretsInString|formatUnknownForSafeLog|redactUrlForLog'
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    apps/admin-web/*|apps/client-web/*|packages/web-config/*)
      if search_file 'console\.(log|info|debug)\s*\(' "$f" | grep -Ev "$CONSOLE_REDACT" | grep -q .; then
        fail "Unredacted console logging in $f — use @fsdp/web-config redaction (rule 19)"
      fi
      ;;
  esac
done

# --- Rule 20: bare except in changed Python (heuristic) ---
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  [[ "$f" == *.py ]] || continue
  case "$f" in
    */tests/*|*_test.py|test_*.py) continue ;;
  esac
  if search_file '^\s*except:\s*$' "$f" | grep -q .; then
    fail "Bare except in $f — catch specific exceptions or re-raise (rule 20)"
  fi
done

I18N_HTTP_ALLOWLIST="${ROOT}/scripts/i18n-http-error-allowlist.txt"
is_i18n_http_allowlisted() {
  local rel="$1"
  [[ -f "$I18N_HTTP_ALLOWLIST" ]] && grep -qxF "$rel" "$I18N_HTTP_ALLOWLIST" 2>/dev/null
}

I18N_MESSAGES_READY=0
[[ -f packages/web-config/messages/en.json ]] && I18N_MESSAGES_READY=1

# --- Rule 32: web-config message locale parity when messages change ---
I18N_MESSAGES_TOUCHED=0
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    packages/web-config/messages/en.json|packages/web-config/messages/parts/en/*)
      I18N_MESSAGES_TOUCHED=1
      ;;
  esac
done
if [[ "$I18N_MESSAGES_READY" -eq 1 && "$I18N_MESSAGES_TOUCHED" -eq 1 ]] && [[ -f scripts/validate-web-config-messages.mjs ]]; then
  if ! node scripts/validate-web-config-messages.mjs; then
    fail "en.json invalid or out of sync with parts/en — run merge + validate (rule 32)"
  fi
  if [[ -d packages/web-config/messages/parts/en ]] && [[ -f scripts/check-web-config-messages-merged.mjs ]]; then
    if ! node scripts/check-web-config-messages-merged.mjs; then
      fail "Message parts out of sync with en.json — run: node scripts/merge-web-config-messages.mjs (rule 32)"
    fi
  fi
fi

if [[ "$I18N_MESSAGES_READY" -eq 1 ]]; then
# --- Rule 32: obvious hardcoded UI literals in changed portal TSX (heuristic) ---
I18N_LITERAL_PATTERNS=(
  'placeholder="[A-Za-z]'
  'title="[A-Za-z]'
  'description="[A-Za-z]'
  'aria-label="[A-Za-z]'
  'submittingLabel="'
  'confirmLabel="[A-Z]'
  '>(Loading|Save|Cancel|Delete|Submit|Back|Settings|Dashboard|Error)[^<{]*<'
  '\? "[A-Z][a-z]'
  ': "(Save|Cancel|Delete|Submit|Generate|Regenerate|Finalize|Publish|Loading|Preparing|Creating|Refreshing)'
)
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    apps/admin-web/src/*|apps/client-web/src/*) ;;
    *) continue ;;
  esac
  [[ "$f" == *.tsx ]] || continue
  case "$f" in
    *.test.tsx|*.stories.tsx|*/icons.tsx) continue ;;
  esac
  for pat in "${I18N_LITERAL_PATTERNS[@]}"; do
    if search_file "$pat" "$f" | grep -q .; then
      fail "Likely hardcoded UI copy in $f — use next-intl keys (rule 32)"
    fi
  done
done

# --- Rule 32: full-portal scan when portal TSX changes (strict checker) ---
# (continued inside I18N_MESSAGES_READY guard)
I18N_PORTAL_SCAN=""
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    apps/admin-web/src/*.tsx) I18N_PORTAL_SCAN="${I18N_PORTAL_SCAN} admin-web" ;;
    apps/client-web/src/*.tsx) I18N_PORTAL_SCAN="${I18N_PORTAL_SCAN} client-web" ;;
  esac
done
if [[ -n "$I18N_PORTAL_SCAN" ]] && [[ -f scripts/check-portal-hardcoded-ui-copy.mjs ]]; then
  for portal in $(echo "$I18N_PORTAL_SCAN" | tr ' ' '\n' | sort -u); do
    [[ -n "$portal" ]] || continue
    if ! node scripts/check-portal-hardcoded-ui-copy.mjs "$portal"; then
      fail "Hardcoded UI copy in $portal — use next-intl keys (rule 32)"
    fi
  done
fi

fi

# --- Rule 31: no str(exc) / wire detail on changed API error and route files ---
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  [[ "$f" == *.py ]] || continue
  case "$f" in
    apps/api/src/api/api/errors/*|apps/api/src/api/api/v1/routes/*) ;;
    *) continue ;;
  esac
  case "$f" in
    */tests/*|*_test.py|test_*.py) continue ;;
  esac
  is_i18n_http_allowlisted "$f" && continue
  if search_file 'detail=str\(' "$f" | grep -q .; then
    fail "HTTP detail=str(exc) in $f — use safe ErrorMessages.get / error_code (rules 06, 31)"
  fi
  if search_file '"detail":\s*str\(' "$f" | grep -q .; then
    fail "Wire detail=str(exc) in $f — use error_code + context only (rule 31)"
  fi
done

WORKER_OPERATOR_ERROR_ALLOWLIST="${ROOT}/scripts/worker-operator-error-allowlist.txt"
is_worker_operator_error_allowlisted() {
  local rel="$1"
  [[ -f "$WORKER_OPERATOR_ERROR_ALLOWLIST" ]] && grep -qxF "$rel" "$WORKER_OPERATOR_ERROR_ALLOWLIST" 2>/dev/null
}

# --- Rule 31: worker handlers must not persist raw exception strings for operators ---
for f in "${TO_VALIDATE[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    apps/worker/src/worker/handlers/*.py) ;;
    *) continue ;;
  esac
  is_worker_operator_error_allowlisted "$f" && continue
  if search_file 'error_message=str\(exc\)' "$f" | grep -q .; then
    fail "Worker error_message=str(exc) in $f — use generation_operator_error_message_from_exception (rule 31)"
  fi
done

# --- Targeted lint (changed files only) ---
PY_FILES=()
for f in "${TO_VALIDATE[@]}"; do
  [[ "$f" == *.py ]] && PY_FILES+=("$f")
done
if [[ ${#PY_FILES[@]} -gt 0 ]]; then
  if command -v uv >/dev/null 2>&1; then
  if ! uv run ruff check --select F,E9 "${PY_FILES[@]}" 2>/dev/null; then
      fail "ruff check failed on Python changes (F/E9)"
    fi
  else
    warn "uv not found — skipped ruff on Python files"
  fi
fi

# --- Rule 27: migration FK index audit (changed migrations only) ---
MIGRATION_TOUCHED=0
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    apps/api/migrations/versions/*.py) MIGRATION_TOUCHED=1 ;;
  esac
done
if [[ "$MIGRATION_TOUCHED" -eq 1 ]] && [[ -f scripts/validate-migration-indexes.py ]]; then
  if command -v uv >/dev/null 2>&1; then
    if ! uv run python scripts/validate-migration-indexes.py --changed 2>/dev/null; then
      fail "Migration index audit failed (rule 27 — docs/database/INDEXING-RUNBOOK.md)"
    fi
  fi
fi

# --- Rule 33: dependency audit when manifests or lockfiles change ---
DEPS_TOUCHED=0
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    package.json|pnpm-lock.yaml|pnpm-workspace.yaml|*/package.json|apps/*/package.json|packages/*/package.json)
      DEPS_TOUCHED=1
      ;;
  esac
done
if [[ "$DEPS_TOUCHED" -eq 1 ]] && [[ -f scripts/validate-dependency-audit.sh ]]; then
  if ! bash scripts/validate-dependency-audit.sh; then
    fail "Dependency audit failed (rule 33 — docs/security/DEPENDENCY-VETTING.md)"
  fi
fi

# --- Rule 34: API performance baselines when bootstrap or DB pool code changes ---
API_PERF_TOUCHED=0
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    apps/api/src/api/bootstrap/app_factory.py|apps/api/src/api/security/database.py)
      API_PERF_TOUCHED=1
      ;;
  esac
done
if [[ "$API_PERF_TOUCHED" -eq 1 ]]; then
  for factory in \
    apps/api/src/api/bootstrap/app_factory.py; do
    if [[ -f "$factory" ]] && ! search_file_quiet 'GZipMiddleware' "$factory"; then
      fail "Missing GZipMiddleware in $factory (rule 34)"
    fi
  done
  for dbsec in \
    apps/api/src/api/security/database.py \
    ; do
    if [[ -f "$dbsec" ]] && ! search_file_quiet 'pool_timeout' "$dbsec"; then
      fail "Missing pool_timeout in $dbsec (rule 34)"
    fi
  done
fi

# --- Next.js type-check + build for touched portal / shared frontend packages ---
NEXT_TOUCHED=0
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    apps/admin-web/*|apps/client-web/*)
      NEXT_TOUCHED=1
      ;;
    packages/ui/*|packages/web-config/*|packages/design-tokens/*)
      NEXT_TOUCHED=1
      ;;
  esac
done
if [[ "$NEXT_TOUCHED" -eq 1 || "$DEPS_TOUCHED" -eq 1 ]] && [[ -f scripts/validate-touched-next-apps.sh ]]; then
  NEXT_ARGS=()
  [[ "$DEPS_TOUCHED" -eq 1 ]] && NEXT_ARGS+=(--deps-touched)
  NEXT_ARGS+=("${TO_VALIDATE[@]}")
  if ! bash scripts/validate-touched-next-apps.sh "${NEXT_ARGS[@]}"; then
    fail "Next.js type-check/build failed on touched apps (rules 13, 30, 34)"
  fi
fi

# --- Config validation when env examples or settings change ---
CONFIG_TOUCHED=0
for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    */.env.example|apps/api/src/api/config/*|apps/worker/src/worker/config/*|packages/config/*)
      CONFIG_TOUCHED=1
      ;;
  esac
done
# --- Rule 42: production build for affected Next.js portals ---
declare -a WEB_BUILD_FILTERS=()
note_web_build_filter() {
  local filter="$1"
  local existing
  if ((${#WEB_BUILD_FILTERS[@]} > 0)); then
    for existing in "${WEB_BUILD_FILTERS[@]}"; do
      [[ "$existing" == "$filter" ]] && return 0
    done
  fi
  WEB_BUILD_FILTERS+=("$filter")
}

for f in "${TO_VALIDATE[@]}"; do
  case "$f" in
    apps/admin-web/*)
      note_web_build_filter "@fsdp/admin-web"
      ;;
    apps/client-web/*)
      note_web_build_filter "@fsdp/client-web"
      ;;
    packages/ui/*|packages/design-tokens/*|packages/web-config/*)
      note_web_build_filter "@fsdp/admin-web"
      if [[ -d apps/client-web ]]; then
        note_web_build_filter "@fsdp/client-web"
      fi
      ;;
  esac
done

if [[ ${#WEB_BUILD_FILTERS[@]} -gt 0 ]]; then
  echo "Rule 42: running production build for ${#WEB_BUILD_FILTERS[@]} workspace(s)..."
  for filter in "${WEB_BUILD_FILTERS[@]}"; do
    echo "  → pnpm --filter ${filter} build"
    if ! pnpm --filter "$filter" build; then
      fail "Production build failed for ${filter} (rule 42 — fix before commit)"
    fi
  done
fi

if [[ "$CONFIG_TOUCHED" -eq 1 ]] && [[ -f scripts/validate-config.py ]]; then
  if command -v uv >/dev/null 2>&1; then
    if ! (
      set -euo pipefail
      export VALIDATE_CONFIG_SKIP_SECRET_HYDRATION=1
      export API_ENVIRONMENT=test
      export API_SERVICE_NAME=api
      export API_DATABASE_URL=postgresql+asyncpg://faculty_user:faculty_password@localhost:5432/fsdp
      export API_REDIS_URL=redis://localhost:6379/0
      export MESSAGING_REDIS_URL=redis://localhost:6379/0
      export MESSAGING_EVENT_BUS_DSN=redis://localhost:6379/1
      export AUTH_JWT_SECRET_KEY=dev-secret-change-in-production-at-least-32-chars
      export CORS_ALLOWED_ORIGINS='["http://localhost:3000","http://localhost:3001"]'
      export FEATURE_ENABLE_EMAIL_NOTIFICATIONS=false
      uv run python scripts/validate-config.py --service api
    ) 2>/dev/null; then
      fail "validate-config.py failed (rule 18)"
    fi
  fi
fi

if [[ "$FAIL" -ne 0 ]]; then
  echo ""
  echo "Rule validation FAILED — fix issues and re-run before commit."
  echo "Agent: complete .cursor/rules/24-secure-code-gate.mdc checklist."
  exit 1
fi

if [[ "$FORCE_FULL" -eq 1 ]] || [[ ! -f "$CHECKPOINT_FILE" ]]; then
  write_checkpoint "${TO_VALIDATE[@]}"
else
  merge_checkpoint_files "${TO_VALIDATE[@]}"
fi

echo "Rule validation PASSED. Checkpoint updated: ${CHECKPOINT_FILE}"
exit 0

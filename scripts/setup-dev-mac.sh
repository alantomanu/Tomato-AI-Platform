#!/usr/bin/env bash
# Install macOS prerequisites and project dependencies for Full Stack Developer Platform.
# Idempotent: skips tools that are already installed and reports their versions.
#
# Usage:
#   ./scripts/setup-dev-mac.sh              # tools + deps + env templates + interactive .env
#   ./scripts/setup-dev-mac.sh --tools-only   # system tools only (no pnpm/uv sync)
#   ./scripts/setup-dev-mac.sh --no-docker    # skip Docker Desktop install check
#   ./scripts/setup-dev-mac.sh --no-prompt    # skip optional env prompts
#
# See docs/DEV.md for running apps after setup.

set -euo pipefail

readonly MIN_NODE_VERSION="20.9.0"
readonly MIN_PYTHON_VERSION="3.11.0"
readonly TARGET_PYTHON_VERSION="3.12"
readonly PNPM_VERSION="8.15.0"
readonly REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

TOOLS_ONLY=false
SKIP_DOCKER=false
SKIP_PROMPT=false

for arg in "$@"; do
  case "$arg" in
    --tools-only) TOOLS_ONLY=true ;;
    --no-docker) SKIP_DOCKER=true ;;
    --no-prompt) SKIP_PROMPT=true ;;
    -h | --help)
      sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (try --help)" >&2
      exit 1
      ;;
  esac
done

log() { printf '\n==> %s\n' "$*"; }
ok() { printf '✓ %s: already installed (%s)\n' "$1" "$2"; }
installing() { printf '→ Installing %s…\n' "$1"; }
warn() { printf '⚠ %s\n' "$*" >&2; }

version_ge() {
  local ver="$1" min="$2"
  [[ "$(printf '%s\n%s\n' "$min" "$ver" | sort -V | tail -n1)" == "$ver" ]]
}

ensure_brew_path() {
  if [[ -x /opt/homebrew/bin/brew ]]; then
    # shellcheck disable=SC1091
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [[ -x /usr/local/bin/brew ]]; then
    # shellcheck disable=SC1091
    eval "$(/usr/local/bin/brew shellenv)"
  fi
}

require_macos() {
  if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "This script is for macOS only. See docs/DEV.md for manual setup on other OSes." >&2
    exit 1
  fi
}

ensure_xcode_clt() {
  log "Xcode Command Line Tools"
  if xcode-select -p &>/dev/null; then
    ok "Xcode CLT" "$(xcode-select -p)"
    return 0
  fi
  installing "Xcode Command Line Tools (GUI prompt — follow the dialog)"
  xcode-select --install || true
  warn "Complete the Xcode CLT install dialog, then re-run this script."
}

ensure_homebrew() {
  log "Homebrew"
  ensure_brew_path
  if command -v brew &>/dev/null; then
    ok "Homebrew" "$(brew --version | head -n1)"
    return 0
  fi
  installing "Homebrew"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  ensure_brew_path
  if ! command -v brew &>/dev/null; then
    warn "Homebrew installed but not on PATH. Add brew to your shell profile, then re-run."
    exit 1
  fi
}

ensure_git() {
  log "Git"
  if command -v git &>/dev/null; then
    ok "Git" "$(git --version)"
    return 0
  fi
  installing "Git (via Homebrew)"
  brew install git
}

node_version_string() {
  node --version 2>/dev/null | sed 's/^v//'
}

ensure_node() {
  log "Node.js (>= ${MIN_NODE_VERSION})"
  if command -v node &>/dev/null; then
    local ver
    ver="$(node_version_string)"
    if version_ge "$ver" "$MIN_NODE_VERSION"; then
      ok "Node.js" "v${ver}"
      return 0
    fi
    warn "Node.js v${ver} is below required v${MIN_NODE_VERSION}; upgrading via Homebrew."
  fi
  ensure_brew_path
  installing "Node.js 22 (Homebrew)"
  brew install node@22
  brew link --overwrite --force node@22 2>/dev/null || true
  hash -r
  if command -v node &>/dev/null && version_ge "$(node_version_string)" "$MIN_NODE_VERSION"; then
    ok "Node.js" "v$(node_version_string)"
  else
    warn "Node.js install finished but version check failed. Ensure node is on PATH."
    exit 1
  fi
}

ensure_corepack() {
  if ! command -v corepack &>/dev/null; then
    installing "Corepack (bundled with Node — enabling)"
    corepack enable
  fi
}

pnpm_version_string() {
  pnpm --version 2>/dev/null
}

ensure_pnpm() {
  log "pnpm (${PNPM_VERSION})"
  ensure_corepack
  if command -v pnpm &>/dev/null; then
    local ver
    ver="$(pnpm_version_string)"
    if [[ "${ver%%.*}" == "8" ]]; then
      ok "pnpm" "v${ver}"
      return 0
    fi
    warn "pnpm v${ver} found; activating pnpm@${PNPM_VERSION} via Corepack."
  fi
  installing "pnpm@${PNPM_VERSION} (Corepack)"
  corepack enable
  corepack prepare "pnpm@${PNPM_VERSION}" --activate
  ok "pnpm" "v$(pnpm_version_string)"
}

python_bin() {
  if command -v "python${TARGET_PYTHON_VERSION}" &>/dev/null; then
    echo "python${TARGET_PYTHON_VERSION}"
  elif command -v python3 &>/dev/null; then
    echo python3
  else
    echo ""
  fi
}

python_version_string() {
  local py
  py="$(python_bin)"
  [[ -n "$py" ]] || return 1
  "$py" --version 2>&1 | awk '{print $2}'
}

ensure_python() {
  log "Python (>= ${MIN_PYTHON_VERSION}; repo uses ${TARGET_PYTHON_VERSION})"
  local py ver
  py="$(python_bin)"
  if [[ -n "$py" ]]; then
    ver="$(python_version_string)"
    if version_ge "$ver" "$MIN_PYTHON_VERSION"; then
      ok "Python" "${ver} (${py})"
      if [[ "${ver}" != "${TARGET_PYTHON_VERSION}"* ]]; then
        warn "Repo .python-version is ${TARGET_PYTHON_VERSION}; you have ${ver}. uv will prefer ${TARGET_PYTHON_VERSION} when syncing."
      fi
      return 0
    fi
    warn "Python ${ver} is below ${MIN_PYTHON_VERSION}; installing python@${TARGET_PYTHON_VERSION}."
  fi
  ensure_brew_path
  installing "Python ${TARGET_PYTHON_VERSION} (Homebrew)"
  brew install "python@${TARGET_PYTHON_VERSION}"
  brew link --overwrite --force "python@${TARGET_PYTHON_VERSION}" 2>/dev/null || true
  hash -r
  py="$(python_bin)"
  if [[ -n "$py" ]] && version_ge "$(python_version_string)" "$MIN_PYTHON_VERSION"; then
    ok "Python" "$(python_version_string) (${py})"
  else
    warn "Python install finished but '${TARGET_PYTHON_VERSION}' is not on PATH."
    warn "Add to ~/.zshrc: export PATH=\"$(brew --prefix python@${TARGET_PYTHON_VERSION} 2>/dev/null)/bin:\$PATH\""
    exit 1
  fi
}

ensure_uv() {
  log "uv (Python package manager)"
  if [[ -d "${HOME}/.local/bin" ]]; then
    export PATH="${HOME}/.local/bin:${PATH}"
  fi
  if command -v uv &>/dev/null; then
    ok "uv" "$(uv --version)"
    return 0
  fi
  installing "uv"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  if [[ -f "${HOME}/.local/bin/env" ]]; then
    # shellcheck disable=SC1091
    source "${HOME}/.local/bin/env"
  fi
  export PATH="${HOME}/.local/bin:${PATH}"
  if command -v uv &>/dev/null; then
    ok "uv" "$(uv --version)"
  else
    warn "uv installed. Add to PATH: export PATH=\"\${HOME}/.local/bin:\${PATH}\""
    exit 1
  fi
}

docker_ready() {
  command -v docker &>/dev/null && docker compose version &>/dev/null
}

ensure_docker() {
  if [[ "${SKIP_DOCKER}" == "true" ]]; then
    log "Docker Desktop (skipped via --no-docker)"
    return 0
  fi
  log "Docker Desktop + Compose v2"
  if docker_ready; then
    ok "Docker" "$(docker --version | head -n1); $(docker compose version | head -n1)"
    if ! docker info &>/dev/null; then
      warn "Docker is installed but the daemon is not running. Open Docker Desktop, then run: uv run infra-up"
    fi
    return 0
  fi
  ensure_brew_path
  if [[ -d "/Applications/Docker.app" ]]; then
    ok "Docker Desktop" "app present — start Docker Desktop from Applications"
    warn "After Docker starts, verify: docker compose version"
    return 0
  fi
  installing "Docker Desktop (Homebrew cask — may require password)"
  brew install --cask docker
  warn "Open Docker Desktop from Applications and complete first-time setup."
  warn "Then re-run this script or continue with: uv run infra-up"
}

copy_env_if_missing() {
  local example="$1" target="$2"
  if [[ -f "${target}" ]]; then
    ok "$(basename "${target}")" "already exists at ${target#${REPO_ROOT}/}"
    return 1
  fi
  if [[ ! -f "${example}" ]]; then
    warn "Missing template: ${example#${REPO_ROOT}/}"
    return 1
  fi
  cp "${example}" "${target}"
  printf '→ Created %s from example\n' "${target#${REPO_ROOT}/}"
  return 0
}

ensure_env_templates() {
  log "Environment file templates"
  local created_any=false
  local pair
  for pair in \
    "apps/api/.env.example:apps/api/.env" \
    "apps/worker/.env.example:apps/worker/.env" \
    "apps/admin-web/.env.example:apps/admin-web/.env" \
    "infra/compose/.env.example:infra/compose/.env" \
    "infra/compose/dev/.env.example:infra/compose/dev/.env"; do
    if copy_env_if_missing "${REPO_ROOT}/${pair%%:*}" "${REPO_ROOT}/${pair##*:}"; then
      created_any=true
    fi
  done
  if [[ "${created_any}" == "true" ]]; then
    export FSDP_ENV_FILES_NEWLY_CREATED=true
  fi
}

# Upsert KEY=value in a dotenv file (uncomments matching commented keys). Safe for special characters in values.
upsert_env() {
  local file="$1" key="$2" value="$3"
  if [[ ! -f "${file}" ]]; then
    warn "Cannot upsert ${key}: missing ${file}"
    return 1
  fi
  export PATH="${HOME}/.local/bin:${PATH}"
  uv run python - "${file}" "${key}" "${value}" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
key, val = sys.argv[2], sys.argv[3]
new_line = f"{key}={val}"
lines = path.read_text(encoding="utf-8").splitlines()
out: list[str] = []
replaced = False
for line in lines:
    stripped = line.lstrip()
    if line.startswith(f"{key}=") or stripped.startswith(f"# {key}=") or stripped.startswith(f"#{key}="):
        out.append(new_line)
        replaced = True
    else:
        out.append(line)
if not replaced:
    out.append(new_line)
text = "\n".join(out)
if text and not text.endswith("\n"):
    text += "\n"
path.write_text(text, encoding="utf-8")
PY
}

prompt_yes_no() {
  local prompt="$1" default="${2:-n}"
  local reply hint="y/N"
  [[ "${default}" == "y" ]] && hint="Y/n"
  while true; do
    printf '%s [%s]: ' "${prompt}" "${hint}"
    read -r reply
    reply="$(echo "${reply}" | tr '[:upper:]' '[:lower:]')"
    if [[ -z "${reply}" ]]; then
      reply="${default}"
    fi
    case "${reply}" in
      y | yes) return 0 ;;
      n | no) return 1 ;;
      *) printf 'Please answer y or n.\n' ;;
    esac
  done
}

generate_bootstrap_secret() {
  if command -v openssl &>/dev/null; then
    openssl rand -hex 32
  else
    uv run python -c "import secrets; print(secrets.token_hex(32))"
  fi
}

configure_application_env() {
  local api_env="${REPO_ROOT}/apps/api/.env"
  local worker_env="${REPO_ROOT}/apps/worker/.env"
  local admin_env="${REPO_ROOT}/apps/admin-web/.env"

  for f in "${api_env}" "${worker_env}" "${admin_env}"; do
    if [[ ! -f "${f}" ]]; then
      warn "Missing ${f#${REPO_ROOT}/} — run without --no-prompt after templates exist."
      return 0
    fi
  done

  local should_prompt=true
  if [[ "${FSDP_ENV_FILES_NEWLY_CREATED:-false}" != "true" ]]; then
    if ! prompt_yes_no "Regenerate the local API / admin-web bootstrap client secret?" "n"; then
      should_prompt=false
    fi
  fi
  if [[ "${should_prompt}" != "true" ]]; then
    return 0
  fi

  log "Application environment (API + admin-web bootstrap client)"

  local bootstrap_id="tomato-admin-web"
  local bootstrap_secret
  bootstrap_secret="$(generate_bootstrap_secret)"
  upsert_env "${api_env}" "API_INITIAL_APPLICATION_CLIENT_ID" "${bootstrap_id}"
  upsert_env "${api_env}" "API_INITIAL_APPLICATION_CLIENT_SECRET" "${bootstrap_secret}"
  upsert_env "${admin_env}" "ADMIN_WEB_FSDP_CLIENT_ID" "${bootstrap_id}"
  upsert_env "${admin_env}" "ADMIN_WEB_FSDP_CLIENT_SECRET" "${bootstrap_secret}"

  ok "Bootstrap BFF client" "${bootstrap_id} (secrets written to api + admin-web .env)"
  warn "Never commit .env files."
}

install_project_dependencies() {
  log "Project dependencies (pnpm + uv)"
  cd "${REPO_ROOT}"
  export PATH="${HOME}/.local/bin:${PATH}"

  if [[ -f "${REPO_ROOT}/package.json" ]]; then
    installing "JavaScript packages (pnpm install)"
    pnpm install
    ok "pnpm workspace" "installed"
  fi

  if ! command -v uv &>/dev/null; then
    warn "uv not on PATH; skipping Python sync"
    return 0
  fi

  installing "Python workspace (uv sync at repo root)"
  uv sync
  ok "Python workspace" "synced (apps/api, apps/worker, packages/*)"
}

print_next_steps() {
  cat <<EOF

Setup complete. Next steps (see docs/DEV.md):

  1. Start Docker Desktop if it is not already running.

  2. Start backing services (PostgreSQL with pgvector, Redis):
       cd ${REPO_ROOT}
       uv run infra-up

  3. Run database migrations:
       pnpm run db:migrate

  4. In separate terminals (from repo root):
       pnpm run dev:api       # http://localhost:8000
       pnpm run dev:admin     # http://localhost:3000

  Health: http://localhost:8000/health  |  Admin bootstrap: http://localhost:3000/bootstrap

EOF
}

main() {
  require_macos
  log "Full Stack Developer Platform — macOS dev setup"
  log "Repository: ${REPO_ROOT}"

  ensure_xcode_clt
  ensure_homebrew
  ensure_brew_path
  ensure_git
  ensure_node
  ensure_pnpm
  ensure_python
  ensure_uv
  ensure_docker

  if [[ "${TOOLS_ONLY}" == "true" ]]; then
    log "Skipping project dependencies and env prompts (--tools-only)"
    print_next_steps
    exit 0
  fi

  ensure_env_templates
  install_project_dependencies

  if [[ "${SKIP_PROMPT}" != "true" ]]; then
    configure_application_env
  else
    log "Skipping optional env prompts (--no-prompt)"
  fi

  print_next_steps
}

main "$@"

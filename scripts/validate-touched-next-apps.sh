#!/usr/bin/env bash
# Type-check and next build for Next.js portals affected by changed paths.
# Usage: scripts/validate-touched-next-apps.sh [--deps-touched] path...
#   --deps-touched  also validate all Next.js portals (manifest/lockfile changes).
#
# Exit 0 only when all targeted checks pass.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DEPS_TOUCHED=0
PATHS=()
for arg in "$@"; do
  case "$arg" in
    --deps-touched) DEPS_TOUCHED=1 ;;
    -h|--help)
      sed -n '2,6p' "$0"
      exit 0
      ;;
    *)
      PATHS+=("$arg")
      ;;
  esac
done

if [[ ${#PATHS[@]} -eq 0 && "$DEPS_TOUCHED" -eq 0 ]]; then
  exit 0
fi

if ! command -v pnpm >/dev/null 2>&1; then
  echo "WARN: pnpm not found — skipped Next.js type-check/build" >&2
  exit 0
fi

PORTAL_TYPECHECK=()
PORTAL_BUILD=()
SHARED_TYPECHECK=()

contains_item() {
  local needle="$1"
  shift
  [[ $# -eq 0 ]] && return 1
  local item
  for item in "$@"; do
    [[ "$item" == "$needle" ]] && return 0
  done
  return 1
}

add_unique_portal_typecheck() {
  local value="$1"
  local item
  if [[ ${#PORTAL_TYPECHECK[@]} -gt 0 ]]; then
    for item in "${PORTAL_TYPECHECK[@]}"; do
      [[ "$item" == "$value" ]] && return 0
    done
  fi
  PORTAL_TYPECHECK+=("$value")
}

add_unique_portal_build() {
  local value="$1"
  local item
  if [[ ${#PORTAL_BUILD[@]} -gt 0 ]]; then
    for item in "${PORTAL_BUILD[@]}"; do
      [[ "$item" == "$value" ]] && return 0
    done
  fi
  PORTAL_BUILD+=("$value")
}

add_unique_shared_typecheck() {
  local value="$1"
  local item
  if [[ ${#SHARED_TYPECHECK[@]} -gt 0 ]]; then
    for item in "${SHARED_TYPECHECK[@]}"; do
      [[ "$item" == "$value" ]] && return 0
    done
  fi
  SHARED_TYPECHECK+=("$value")
}

add_portal() {
  local filter="$1"
  add_unique_portal_typecheck "$filter"
  add_unique_portal_build "$filter"
}

add_all_portals() {
  add_portal "@fsdp/admin-web"
  if [[ -d apps/client-web ]]; then
    add_portal "@fsdp/client-web"
  fi
}

map_shared_package() {
  local prefix="$1"
  shift
  add_unique_shared_typecheck "$prefix"
  local portal
  for portal in "$@"; do
    add_portal "$portal"
  done
}

if [[ "$DEPS_TOUCHED" -eq 1 ]]; then
  add_all_portals
fi

for f in "${PATHS[@]}"; do
  [[ -z "$f" ]] && continue
  case "$f" in
    apps/admin-web/*) add_portal "@fsdp/admin-web" ;;
    apps/client-web/*) add_portal "@fsdp/client-web" ;;
    packages/ui/*)
      map_shared_package "@fsdp/ui" "@fsdp/admin-web"
      [[ -d apps/client-web ]] && add_portal "@fsdp/client-web"
      ;;
    packages/web-config/*)
      map_shared_package "@fsdp/web-config" "@fsdp/admin-web"
      [[ -d apps/client-web ]] && add_portal "@fsdp/client-web"
      ;;
    packages/design-tokens/*)
      map_shared_package "@fsdp/design-tokens" "@fsdp/admin-web"
      [[ -d apps/client-web ]] && add_portal "@fsdp/client-web"
      ;;
  esac
done

if [[ ${#PORTAL_TYPECHECK[@]} -eq 0 && ${#SHARED_TYPECHECK[@]} -eq 0 ]]; then
  exit 0
fi

FAIL=0
fail() { echo "FAIL: $*" >&2; FAIL=1; }

run_pnpm() {
  local label="$1"
  shift
  echo "=== Next validation: ${label} ==="
  if ! pnpm "$@"; then
    fail "${label} failed"
    return 1
  fi
}

SHARED_ORDER=(
  "@fsdp/design-tokens"
  "@fsdp/web-config"
  "@fsdp/ui"
)
for pkg in "${SHARED_ORDER[@]}"; do
  [[ ${#SHARED_TYPECHECK[@]} -eq 0 ]] && break
  if contains_item "$pkg" "${SHARED_TYPECHECK[@]}"; then
    run_pnpm "${pkg} type-check" --filter "$pkg" type-check || true
  fi
done

PORTAL_ORDER=("@fsdp/admin-web")
[[ -d apps/client-web ]] && PORTAL_ORDER+=("@fsdp/client-web")

for portal in "${PORTAL_ORDER[@]}"; do
  [[ ${#PORTAL_TYPECHECK[@]} -eq 0 ]] && break
  if contains_item "$portal" "${PORTAL_TYPECHECK[@]}"; then
    run_pnpm "${portal} type-check" --filter "$portal" type-check || true
  fi
done

for portal in "${PORTAL_ORDER[@]}"; do
  [[ ${#PORTAL_BUILD[@]} -eq 0 ]] && break
  if contains_item "$portal" "${PORTAL_BUILD[@]}"; then
    run_pnpm "${portal} build" --filter "$portal" build || true
  fi
done

if [[ "$FAIL" -ne 0 ]]; then
  echo ""
  echo "Next.js validation FAILED — fix type-check/build errors before commit."
  exit 1
fi

echo "Next.js validation PASSED (${#PORTAL_BUILD[@]} portal build(s), ${#SHARED_TYPECHECK[@]} shared type-check(s))."
exit 0

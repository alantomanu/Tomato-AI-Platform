#!/usr/bin/env bash
# If checked out on main/master, create a feature branch and switch to it (keeps working tree).
# Usage: scripts/ensure-feature-branch.sh [branch-name]
# If branch-name omitted, uses pra-local-<timestamp> (agent should pass pra-<n>-<slug> when known).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

current="$(git branch --show-current 2>/dev/null || true)"

if [[ -z "$current" ]]; then
  echo "error: detached HEAD — checkout or create a branch first." >&2
  exit 1
fi

case "$current" in
  main|master)
    if [[ -n "${1:-}" ]]; then
      new_branch="$1"
    else
      new_branch="pra-local-$(date +%Y%m%d-%H%M%S)"
    fi
    if git show-ref --verify --quiet "refs/heads/${new_branch}"; then
      echo "error: branch '${new_branch}' already exists; pass a different name." >&2
      exit 1
    fi
    echo "On '${current}' — creating and switching to feature branch '${new_branch}' (never commit on main)."
    git checkout -b "$new_branch"
    echo "$new_branch"
    exit 0
    ;;
  *)
    echo "Already on feature branch '${current}'."
    echo "$current"
    exit 0
    ;;
esac

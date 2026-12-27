#!/usr/bin/env bash
# Fetches latest main from origin and merges it into the current branch.
# Exits non-zero if the merge conflicts (resolve manually, then commit).
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "git-merge-origin-main: not a git repository or no commits" >&2
  exit 1
fi

current_branch="$(git branch --show-current || true)"
if [[ -z "${current_branch}" ]]; then
  echo "git-merge-origin-main: detached HEAD — checkout a branch first" >&2
  exit 1
fi

if [[ "${current_branch}" == "main" ]]; then
  echo "git-merge-origin-main: already on main; use: git pull origin main" >&2
  exit 0
fi

echo "git-merge-origin-main: fetching origin main…"
git fetch origin main

if git merge-base --is-ancestor origin/main HEAD 2>/dev/null; then
  echo "git-merge-origin-main: branch already includes origin/main — nothing to merge"
  exit 0
fi

echo "git-merge-origin-main: merging origin/main into ${current_branch}…"
git merge origin/main -m "Merge origin/main"

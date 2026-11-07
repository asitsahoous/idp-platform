#!/usr/bin/env bash
# Align this clone with GitHub main (Codex output folders, Cursor, or manual clones).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "error: not a git repository: $ROOT" >&2
  exit 1
fi

echo "== repository: $ROOT"
echo "== remote"
git remote -v | sed -n '1,2p'

git fetch origin

MAIN_SHA="$(git rev-parse origin/main)"
LOCAL_SHA="$(git rev-parse HEAD)"
read -r BEHIND AHEAD <<<"$(git rev-list --left-right --count HEAD...origin/main)"

echo "== alignment"
echo "   origin/main : ${MAIN_SHA:0:12}"
echo "   HEAD        : ${LOCAL_SHA:0:12}"
echo "   behind/ahead: $BEHIND / $AHEAD"

if [ -n "$(git status --porcelain)" ]; then
  echo ""
  echo "Uncommitted changes detected. Stashing (including untracked) before sync..."
  git stash push -u -m "align-local-with-github-$(date +%Y%m%d-%H%M%S)"
  STASHED=1
else
  STASHED=0
fi

if [ "$AHEAD" -gt 0 ]; then
  RESCUE="rescue/local-only-$(date +%Y%m%d-%H%M%S)"
  echo ""
  echo "Local commits not on origin/main ($AHEAD). Creating backup branch: $RESCUE"
  git branch "$RESCUE"
  git log origin/main..HEAD --oneline
  echo ""
  echo "Push the rescue branch before discarding local-only history:"
  echo "  git push -u origin $RESCUE"
  read -r -p "Continue fast-forward to origin/main anyway? [y/N] " yn
  case "$yn" in
    [yY]*) ;;
    *)
      echo "Aborted. Your work is on branch $RESCUE."
      exit 2
      ;;
  esac
fi

git switch main 2>/dev/null || git checkout -B main origin/main
git pull --ff-only origin main

if [ "$STASHED" -eq 1 ]; then
  echo ""
  echo "Restoring stash (resolve conflicts manually if any)..."
  git stash pop || true
fi

if command -v uv >/dev/null 2>&1; then
  echo ""
  echo "== uv sync"
  uv sync
fi

echo ""
echo "== done"
echo "   HEAD is now $(git rev-parse --short HEAD) (should match origin/main)"
git status -sb

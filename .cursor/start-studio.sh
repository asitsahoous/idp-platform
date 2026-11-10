#!/usr/bin/env bash
# Boot Studio API on 0.0.0.0:8000 for Cloud Agent port forwarding.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export IDP_ENV=test
export IDP_OIDC_TEST_MODE=true
export IDP_OIDC_HS256_TEST_KEY="acceptance-test-key-which-is-at-least-32-bytes"
export IDP_DATABASE_URL="${IDP_DATABASE_URL:-postgresql:///idp}"
export IDP_ARTIFACT_ROOT="${IDP_ARTIFACT_ROOT:-/tmp/idp-studio-demo-artifacts}"
mkdir -p "$IDP_ARTIFACT_ROOT"

if command -v pg_isready >/dev/null 2>&1; then
  sudo service postgresql start 2>/dev/null || true
  for _ in $(seq 1 30); do
    pg_isready -q && break
    sleep 0.5
  done
fi

if ! psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='idp'" | grep -q 1; then
  createdb idp 2>/dev/null || psql -d postgres -c "CREATE DATABASE idp;" 2>/dev/null || true
fi

TMUX=(tmux -f /exec-daemon/tmux.portal.conf)
SESSION="${IDP_STUDIO_TMUX_SESSION:-idp-studio-demo}"
if ! "${TMUX[@]}" has-session -t "$SESSION" 2>/dev/null; then
  export IDP_ENV IDP_OIDC_TEST_MODE IDP_OIDC_HS256_TEST_KEY IDP_DATABASE_URL IDP_ARTIFACT_ROOT
  "${TMUX[@]}" new-session -d -s "$SESSION" -c "$ROOT" -- bash -l -c \
    "uv run uvicorn idp_platform.api.app:app --host 0.0.0.0 --port 8000 --log-level info"
  "${TMUX[@]}" new-window -t "$SESSION" -c "$ROOT" -n worker -- bash -l -c \
    "uv run idp worker --poll-interval 2"
fi

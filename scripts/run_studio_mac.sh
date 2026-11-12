#!/usr/bin/env bash
# One-terminal Mac demo: PostgreSQL check, migrations, API + worker (test OIDC mode).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export IDP_ENV=test
export IDP_OIDC_TEST_MODE=true
export IDP_OIDC_HS256_TEST_KEY="acceptance-test-key-which-is-at-least-32-bytes"
export IDP_DATABASE_URL="${IDP_DATABASE_URL:-postgresql:///idp}"
export IDP_ARTIFACT_ROOT="${IDP_ARTIFACT_ROOT:-${ROOT}/.data/studio-artifacts}"
mkdir -p "$IDP_ARTIFACT_ROOT"

# Homebrew PostgreSQL@17 on Apple Silicon (no-op if already on PATH)
if [[ "$(uname -s)" == "Darwin" ]] && [[ -d /opt/homebrew/opt/postgresql@17/bin ]]; then
  export PATH="/opt/homebrew/opt/postgresql@17/bin:${PATH}"
fi

"$ROOT/scripts/ensure_local_idp_db.sh"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found. Install: brew install uv" >&2
  exit 1
fi

uv sync -q
uv run idp migrate

HOST="${IDP_BIND_HOST:-127.0.0.1}"
PORT="${IDP_BIND_PORT:-8000}"
WORKER_PID=""

cleanup() {
  if [[ -n "$WORKER_PID" ]] && kill -0 "$WORKER_PID" 2>/dev/null; then
    kill "$WORKER_PID" 2>/dev/null || true
    wait "$WORKER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

uv run idp worker --poll-interval 2 &
WORKER_PID=$!

TOKEN_CMD="IDP_ENV=test IDP_OIDC_TEST_MODE=true IDP_OIDC_HS256_TEST_KEY=\"acceptance-test-key-which-is-at-least-32-bytes\" uv run idp dev-token"

cat <<EOF

Studio is starting on http://${HOST}:${PORT}/playground

1. Open the URL in your browser.
2. Mint a token (copy the whole line):
     ${TOKEN_CMD}
3. Paste the token in the playground → "Use token".
4. Use Quick run or upload a fixture under fixtures/ or samples/.

Worker PID: ${WORKER_PID} (stopped when you Ctrl+C this script).

EOF

exec uv run uvicorn idp_platform.api.app:app --host "$HOST" --port "$PORT" --log-level info

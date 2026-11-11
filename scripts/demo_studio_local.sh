#!/usr/bin/env bash
# Local Iron Mountain Studio demo API (test identity + PostgreSQL).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export IDP_ENV=test
export IDP_OIDC_TEST_MODE=true
export IDP_OIDC_HS256_TEST_KEY="acceptance-test-key-which-is-at-least-32-bytes"
export IDP_DATABASE_URL="${IDP_DATABASE_URL:-postgresql:///idp}"
export IDP_ARTIFACT_ROOT="${IDP_ARTIFACT_ROOT:-${ROOT}/.data/studio-artifacts}"
mkdir -p "$IDP_ARTIFACT_ROOT"
if [[ "$(uname -s)" == "Darwin" ]] && [[ -d /opt/homebrew/opt/postgresql@17/bin ]]; then
  export PATH="/opt/homebrew/opt/postgresql@17/bin:${PATH}"
fi
"$ROOT/scripts/ensure_local_idp_db.sh"
uv run idp migrate
HOST="${IDP_BIND_HOST:-127.0.0.1}"
echo "API only. In a second terminal: export IDP_DATABASE_URL=${IDP_DATABASE_URL} && uv run idp worker --poll-interval 2"
echo "Or use one terminal: ./scripts/run_studio_mac.sh"
exec uv run uvicorn idp_platform.api.app:app --host "$HOST" --port 8000

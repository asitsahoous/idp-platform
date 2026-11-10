#!/usr/bin/env bash
# Local Iron Mountain Studio demo API (test identity + PostgreSQL).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export IDP_ENV=test
export IDP_OIDC_TEST_MODE=true
export IDP_OIDC_HS256_TEST_KEY="acceptance-test-key-which-is-at-least-32-bytes"
export IDP_DATABASE_URL="${IDP_DATABASE_URL:-postgresql:///postgres}"
export IDP_ARTIFACT_ROOT="${IDP_ARTIFACT_ROOT:-/tmp/idp-studio-demo-artifacts}"
mkdir -p "$IDP_ARTIFACT_ROOT"
HOST="${IDP_BIND_HOST:-127.0.0.1}"
exec uv run uvicorn idp_platform.api.app:app --host "$HOST" --port 8000

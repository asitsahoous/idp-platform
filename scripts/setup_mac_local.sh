#!/usr/bin/env bash
# First-time Mac setup: deps, database, migrations, smoke health check.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This helper targets macOS. On Linux use: uv sync && ./scripts/ensure_local_idp_db.sh && uv run idp migrate"
fi

if [[ -d /opt/homebrew/opt/postgresql@17/bin ]]; then
  export PATH="/opt/homebrew/opt/postgresql@17/bin:${PATH}"
fi

need() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing: $1 — install with Homebrew (see docs/local-setup-mac.md)" >&2
    exit 1
  fi
}

need git
need uv
need psql

if ! pg_isready -q 2>/dev/null; then
  echo "Starting PostgreSQL via brew services (if installed)..."
  brew services start postgresql@17 2>/dev/null || true
  sleep 2
  pg_isready -q || { echo "Start Postgres manually: brew services start postgresql@17" >&2; exit 1; }
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  # Homebrew default: peer auth on local socket
  if grep -q 'postgresql://idp@localhost' .env 2>/dev/null; then
    :
  fi
  echo "Created .env from .env.example"
fi

export IDP_DATABASE_URL="${IDP_DATABASE_URL:-postgresql:///idp}"
"$ROOT/scripts/ensure_local_idp_db.sh"

uv sync
uv run idp migrate

if curl -fsS "http://127.0.0.1:8000/healthz" >/dev/null 2>&1; then
  echo "Health: API already running on :8000"
else
  echo "Migrations applied. Start Studio:"
  echo "  ./scripts/run_studio_mac.sh"
fi

echo "Optional full test (slow):"
echo "  export IDP_ACCEPTANCE_MAINTENANCE_URL=postgresql:///postgres"
echo "  uv run python scripts/verify_build_complete.py --full"

#!/usr/bin/env bash
# Ensure PostgreSQL is up and the target database exists (macOS Homebrew or Linux).
set -euo pipefail

DATABASE_URL="${IDP_DATABASE_URL:-postgresql:///idp}"

_db_name_from_url() {
  local url="$1"
  local path="${url#*://}"
  path="${path#*/}"          # drop host part for postgresql://user@host:port/db
  if [[ "$path" == /* ]]; then
    path="${path#/}"          # postgresql:///dbname
  fi
  path="${path%%\?*}"
  if [[ -z "$path" || "$path" == *"/"* && "$path" != *"@"* ]]; then
    # postgresql://host only — default
    echo "idp"
    return
  fi
  # postgresql:///idp or user@.../idp
  echo "${path##*/}"
}

DB_NAME="$(_db_name_from_url "$DATABASE_URL")"

if ! command -v psql >/dev/null 2>&1; then
  cat >&2 <<EOF
PostgreSQL client (psql) not found.

On Mac:
  brew install postgresql@17
  echo 'export PATH="/opt/homebrew/opt/postgresql@17/bin:\$PATH"' >> ~/.zshrc
  source ~/.zshrc
  brew services start postgresql@17
EOF
  exit 1
fi

if ! pg_isready -q 2>/dev/null; then
  cat >&2 <<EOF
PostgreSQL is not accepting connections.

On Mac:
  brew services start postgresql@17
  # or: pg_ctl -D /opt/homebrew/var/postgresql@17 start
EOF
  exit 1
fi

if ! psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" 2>/dev/null | grep -q 1; then
  echo "Creating database: ${DB_NAME}"
  if command -v createdb >/dev/null 2>&1; then
    createdb "${DB_NAME}" 2>/dev/null || psql -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"${DB_NAME}\";"
  else
    psql -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"${DB_NAME}\";"
  fi
fi

export IDP_DATABASE_URL="$DATABASE_URL"
echo "OK: database '${DB_NAME}' ready (${DATABASE_URL})"

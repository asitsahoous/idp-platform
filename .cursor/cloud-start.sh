#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

if ! command -v psql >/dev/null 2>&1; then
  echo "postgresql client missing; run cloud-install.sh first" >&2
  exit 1
fi

sudo service postgresql start >/dev/null 2>&1 || true
until pg_isready -q 2>/dev/null; do sleep 1; done

sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'idp') THEN
    CREATE ROLE idp LOGIN PASSWORD 'localdev';
  ELSE
    ALTER ROLE idp PASSWORD 'localdev';
  END IF;
END $$;
ALTER ROLE postgres PASSWORD 'localdev';
SELECT 1 FROM pg_database WHERE datname = 'idp';
SQL

if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='idp'" | grep -q 1; then
  sudo -u postgres createdb -O idp idp
fi
sudo -u postgres psql -d idp -c "GRANT ALL ON SCHEMA public TO idp;" >/dev/null 2>&1 || true

if [[ ! -f .env ]]; then
  cp .cursor/dev.env .env
fi

uv run idp migrate >/tmp/idp-migrate.log 2>&1 || {
  cat /tmp/idp-migrate.log >&2
  exit 1
}

for svc in idp-api idp-worker; do
  tmux -f /exec-daemon/tmux.portal.conf has-session -t "$svc" 2>/dev/null && continue
  case "$svc" in
    idp-api)
      tmux -f /exec-daemon/tmux.portal.conf new-session -d -s "$svc" -c "$ROOT" \
        "uv run idp serve --host 127.0.0.1 --port 8000 2>&1 | tee /tmp/idp-api.log"
      ;;
    idp-worker)
      tmux -f /exec-daemon/tmux.portal.conf new-session -d -s "$svc" -c "$ROOT" \
        "uv run idp worker 2>&1 | tee /tmp/idp-worker.log"
      ;;
  esac
done

for _ in $(seq 1 60); do
  if curl -sf http://127.0.0.1:8000/readyz >/dev/null 2>&1; then
    echo "IDP API ready at http://127.0.0.1:8000"
    exit 0
  fi
  sleep 1
done
echo "API did not become ready; see /tmp/idp-api.log" >&2
exit 1

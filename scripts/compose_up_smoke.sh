#!/usr/bin/env bash
# Bring up the local Compose stack, probe /readyz, tear down. Skips when Docker is absent.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if ! command -v docker >/dev/null 2>&1; then
  echo "compose_up_smoke: SKIP (docker not installed)"
  exit 0
fi
ENV_FILE="${ROOT}/deploy/compose.env.example"
COMPOSE=(docker compose --env-file "$ENV_FILE" -f "${ROOT}/docker-compose.yml")
export IDP_POSTGRES_PASSWORD="${IDP_POSTGRES_PASSWORD:-acceptance-compose-smoke}"
export IDP_OIDC_ISSUER="${IDP_OIDC_ISSUER:-https://idp.example.invalid}"
export IDP_OIDC_JWKS_URL="${IDP_OIDC_JWKS_URL:-https://idp.example.invalid/.well-known/jwks.json}"
"${COMPOSE[@]}" config >/dev/null
cleanup() {
  if [ "${IDP_COMPOSE_SMOKE_DESTROY_VOLUMES:-0}" = "1" ]; then
    "${COMPOSE[@]}" down -v
  else
    "${COMPOSE[@]}" down
  fi
}
trap cleanup EXIT
"${COMPOSE[@]}" up -d --wait --timeout 300
for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8000/readyz >/dev/null; then
    echo "compose_up_smoke: readyz OK"
    exit 0
  fi
  sleep 2
done
echo "compose_up_smoke: /readyz did not become healthy" >&2
exit 1

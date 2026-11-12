# M5 operations: logs, metrics, audit, retention, recovery, Compose

> Canonical M5 overview: [m5-evaluation-gates-promotion-ops.md](m5-evaluation-gates-promotion-ops.md). This file is the operations increment.

## Logs
JSON lines on stdout (`IDP_LOG_LEVEL`). Each request logs `request_id` (echoed as `X-Request-ID`), the route template, status, duration, `run_id` when the path names a run/package, and a 12-character hash of the tenant. Tokens, document values and clear tenant IDs are never logged.

## Metrics
`GET /metrics` (Prometheus text, unauthenticated for scrapers): `idp_http_requests_total{method,route,status}` and `idp_http_request_duration_seconds_{sum,count}`. Labels are route templates and status classes only, so cardinality is bounded and no tenant, run or document data appears. Keep the port off public networks.

## Audit export
`GET /v1/audit/export` (admin) or `idp audit-export --tenant T --output F`. NDJSON of governance records only (releases, evaluations, approvals, release events, routing decisions, tripwires, freezes, retention policies) — never document values or artifact bytes. Each line embeds the previous line's SHA-256 and a trailer carries the count and head hash, so edits, removals and reordering are detectable. Verify with `idp audit-export --tenant T --output F --verify`.

## Retention
`POST/GET /v1/retention-policies` (admin / reviewer). Policy records are append-only; the latest per class wins. They drive a **report-only** eligibility count (`idp retention-report --tenant T`). Nothing deletes evidence, and legal hold forces zero purge-eligible records. Any future purge needs its own approved, audited change.

## Recovery
`GET /v1/ops/recovery` (admin) or `idp recovery-report [--tenant T]` lists stale `PENDING`/`RUNNING` runs without a live lease and unpublished outbox rows. It is read-only; running `idp worker` re-leases stale work with fencing. Backups and restore drills: see `local-backup-restore.md`.

## Compose
`docker compose up --build` after copying `deploy/compose.env.example` to `.env` and setting `IDP_POSTGRES_PASSWORD`. Services: Postgres, API, worker, shared artifact volume, in-network Ollama, Prometheus. No hosted-model endpoints are configured. The API runs real OIDC validation; supply issuer/JWKS settings for your IdP (the local HS256 test mode is for `IDP_ENV=local|test` only). The Compose files were authored but not smoke-tested on this machine (Docker unavailable).

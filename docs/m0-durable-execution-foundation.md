# Milestone M0: Durable Execution, Storage & Audit Foundation

> **In plain language:** M0 is the safety net. It makes sure every document job is written down permanently, cannot be processed twice by accident, and can resume if a worker crashes. Nothing gets lost, and there is a full history of what happened.

Milestone M0 establishes the deterministic execution foundation, PostgreSQL 17 transactional state store, content-addressed artifact repository, and immutable audit log for the IDP platform. It guarantees that every document processing run executes predictably, records an append-only event stream, safely handles worker crashes and retries via lease fencing, and maintains cryptographic provenance.

---

## 1. Overview & Scope

### In-Scope
- **Durable Workflow Runtime:** LangGraph-orchestrated execution graph backed by PostgreSQL state checkpoints.
- **Authoritative Relational Store:** PostgreSQL 17 tables for package runs, execution context, append-only events, worker leases, and transactional outbox.
- **Content-Addressed Artifact Store:** SHA-256 digested blob storage for incoming documents, intermediate parse structures, and final extraction payloads.
- **Lease Fencing & Crash Recovery:** Time-bounded distributed worker leases with monotonic claim tokens to prevent split-brain processing.
- **Idempotent API Boundary:** Scoped `(tenant_id, idempotency_key)` request deduplication on all mutating operations.
- **Append-Only Audit Log:** Database triggers forbidding any `UPDATE` or `DELETE` on historical execution events.

### Out-of-Scope (Boundaries)
- M0 does **not** perform document understanding, model inference, or extraction logic (introduced in M1).
- M0 does **not** create learning candidates, fine-tune models, or modify runtime rules.
- M0 does **not** support multi-document packet coordination (deferred to M3).

---

## 2. Concept & Architecture in Detail

```mermaid
flowchart TD
    Client[API Client] -->|POST /v1/packages/runs + Idempotency-Key| API[FastAPI Ingress]
    API -->|Store Raw Payload & Hash| ArtifactStore[SHA-256 Artifact Store]
    API -->|INSERT package_runs + context| DB[(PostgreSQL 17)]
    API -->|INSERT outbox_events| DB
    Worker[Distributed Worker Node] -->|Claim Lease with Fencing Token| DB
    Worker -->|Execute LangGraph Node| Graph[LangGraph Execution Graph]
    Graph -->|Append Event| DB
    Graph -->|Checkpoint Node State| DB
    Worker -->|Publish Outbox Event| Bus[Message Bus / Webhook]
```

### Core Invariants

1. **Deterministic Execution:**
   Every package run records its exact runtime pins in `package_execution_context` (including graph version, state schema version, sector, document type, and type digest). Workers refuse execution if local configurations diverge from these pinned digests.

2. **Strict Lease Fencing:**
   Worker nodes acquire exclusive execution leases recorded in `execution_leases` with an expiration (`claimed_until`) and monotonic `claim_token`. If a worker encounters network latency or stalls, an expired lease may be reclaimed; any subsequent write by the stale worker is rejected via fencing checks.

3. **Transactional Outbox Pattern:**
   External events (notifications, webhooks, downstream triggers) are never emitted directly inside the HTTP request or worker loop. Instead, they are written transactionally to `outbox_events` in the same PostgreSQL transaction as the state transition. A background publisher drains unpublished outbox rows.

4. **Append-Only Execution History:**
   The `execution_events` table captures every lifecycle transition (`RUN_CREATED`, `EXECUTION_STARTED`, `NODE_COMPLETED`, `EXECUTION_COMPLETED`, etc.). A database trigger (`reject_execution_event_mutation`) raises a fatal exception on any `UPDATE` or `DELETE`.

---

## 3. Milestone Gates & Verification Criteria

| Gate Name | Trigger Point | Verification Condition | Action on Failure | Exit Status |
|---|---|---|---|---|
| **Idempotency Gate** | API Ingress (`POST /v1/packages/runs`) | Check `(tenant_id, idempotency_key)`. If exists with identical `request_digest`, return cached run. If digest differs, reject. | Reject with HTTP `409 Conflict`. | `REJECTED_DUPLICATE` |
| **Artifact Digest Gate** | Artifact Registration | Compute SHA-256 of uploaded raw bytes and compare to client-supplied or recorded hash. | Reject upload with HTTP `422 Unprocessable Entity`. | `DIGEST_MISMATCH` |
| **Runtime Pinning Gate** | Worker Job Ingestion | Resolve graph version, schema version, and type digest against local registry. | Transition run to `FAILED` with `VERSION_BLOCKED` reason; append failure event. | `FAILED` |
| **Lease Fencing Gate** | Worker Node Transition | Verify `claim_token` matches currently active lease in `package_runs` / `execution_leases`. | Abort processing immediately; release lease; drop execution lock. | `FENCE_REJECTED` |
| **Append-Only Trigger Gate** | Any database update | PostgreSQL trigger `execution_events_no_update` fires on any non-insert query. | Database transaction rollback with SQL exception `'execution_events is append-only'`. | `TRANSACTION_ABORTED` |

---

## 4. Storage Schemas & Database DDL

### Schema Migrations: `001_initial.sql`, `002_outbox_claim_fencing.sql`, `003_execution_context.sql`

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Package Runs Table
CREATE TABLE package_runs (
    run_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    source_artifact JSONB NOT NULL,
    sector_id TEXT NOT NULL,
    document_type_id TEXT NOT NULL,
    type_version TEXT NOT NULL,
    type_digest TEXT NOT NULL,
    graph_version TEXT NOT NULL,
    state_schema_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING','RUNNING','PARKED','COMPLETED','FAILED')),
    current_node TEXT,
    execution_context JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX package_runs_tenant_created_idx
    ON package_runs (tenant_id, created_at DESC);

-- 2. Append-Only Execution Events Table
CREATE TABLE execution_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    event_type TEXT NOT NULL,
    event_version INTEGER NOT NULL DEFAULT 1,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX execution_events_run_idx
    ON execution_events (run_id, event_id);

-- Enforce Immutability via Trigger
CREATE OR REPLACE FUNCTION reject_execution_event_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'execution_events is append-only';
END;
$$;

CREATE TRIGGER execution_events_no_update
    BEFORE UPDATE OR DELETE ON execution_events
    FOR EACH ROW EXECUTE FUNCTION reject_execution_event_mutation();

-- 3. Transactional Outbox Events Table
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    claimed_until TIMESTAMPTZ,
    claim_token UUID
);

CREATE INDEX outbox_ready_idx
    ON outbox_events (created_at)
    WHERE published_at IS NULL;

-- 4. Distributed Worker Leases Table
CREATE TABLE execution_leases (
    lease_name TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    claim_token UUID NOT NULL,
    acquired_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    claimed_until TIMESTAMPTZ NOT NULL
);
```

---

## 5. HTTP API Schemas

### Create Package Run
`POST /v1/packages/runs`

**Headers:**
- `Idempotency-Key: <UUID | String>` (Required)
- `Authorization: Bearer <token>`
- `Content-Type: application/json`

**Request Body Schema:**
```json
{
  "tenant_id": "tenant-corp-01",
  "sector_id": "trade_finance",
  "document_type_id": "bill_of_lading",
  "source_artifact": {
    "artifact_id": "art_9f8e7d6c",
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "byte_size": 204850,
    "media_type": "application/pdf"
  },
  "execution_context": {
    "workflow": "langgraph_v1",
    "environment": "production"
  }
}
```

**Response (201 Created / 200 OK):**
```json
{
  "run_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "tenant_id": "tenant-corp-01",
  "status": "PENDING",
  "sector_id": "trade_finance",
  "document_type_id": "bill_of_lading",
  "type_version": "v1",
  "type_digest": "a1b2c3d4e5f6...",
  "graph_version": "1.0.0",
  "created_at": "2026-11-12T14:00:00Z",
  "updated_at": "2026-11-12T14:00:00Z"
}
```

### Get Package Run
`GET /v1/packages/runs/{run_id}`

**Response (200 OK):**
```json
{
  "run_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "tenant_id": "tenant-corp-01",
  "status": "COMPLETED",
  "current_node": "finalize_extraction",
  "acceptance_state": "AUTO_ACCEPTED",
  "created_at": "2026-11-12T14:00:00Z",
  "updated_at": "2026-11-12T14:00:15Z"
}
```

---

## 6. Verification & Implementation References

- **Migration Scripts:** `src/idp_platform/storage/migrations/001_initial.sql`, `002_outbox_claim_fencing.sql`, `003_execution_context.sql`
- **PostgreSQL Repository:** `src/idp_platform/storage/postgres.py`
- **Worker Lease Manager:** `src/idp_platform/worker/lease.py`
- **Outbox Relay:** `src/idp_platform/worker/outbox.py`
- **Acceptance Verification Command:**
  ```bash
  python -m unittest tests/test_durable_execution.py
  python scripts/verify_build_complete.py --phase m0
  ```

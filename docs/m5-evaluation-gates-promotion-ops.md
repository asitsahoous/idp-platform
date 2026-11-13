# Milestone M5: Statistical Evaluation, Governed Promotion, Canary Routing & Production Operations

> **In plain language:** M5 controls when an improvement is allowed to go live. It must pass a separate test set and be approved by two different admins. It then rolls out slowly, starting with a small share of traffic, and can be rolled back or automatically pulled back if problems appear. A freeze switch can stop all changes at once, and every step is recorded in a tamper-evident audit log.

This is the **single M5 specification**. Former increment notes (`m5-operations.md`, `m5-playground-promotion-plan.md`) are merged into [section 6](#6-local-playground-promotion-loop-and-operations-code).

Milestone M5 represents the pinnacle of the continuous learning governance framework. It delivers the **Held-Out Evaluation Runner**, **Statistical Evaluation Gates**, **Calibration Verification**, **Dual-Admin Promotion Approval**, the **Governed Release State Machine**, **Deterministic Hash-Bucket Canary Routing**, **Automatic `INVALID_PIN` Demotion**, the **Emergency Learning Freeze**, and the **Cryptographically Hash-Chained Audit Export**.

---

## 1. Overview & Scope

### In-Scope
- **Held-Out Evaluation Runner:** Server-side batch evaluation of candidate releases against sealed, held-out dataset snapshots.
- **Statistical Safety Gates:**
  1. *Critical Escape Veto:* Zero permitted false-positive acceptances on critical fields.
  2. *Downstream Accuracy:* Statistically significant improvement or non-inferiority on target metrics.
  3. *Minimum Stratum Representation:* At least 50 samples per layout/source stratum.
- **Model Calibration Verification:** Enforcing Expected Calibration Error (ECE) $\le 0.10$, sample count $\ge 50$, and report age $\le 30$ days for any model-backed candidate.
- **Dual-Admin Authorization:** Requiring two distinct senior administrative sign-offs before any release can leave `EVALUATED` status.
- **Governed Release Lifecycle:** Nine-state finite state machine (`DRAFT`, `EVALUATED`, `INCONCLUSIVE`, `APPROVED`, `SHADOW`, `CANARY`, `ACTIVE`, `ROLLED_BACK`, `DEMOTED`).
- **Deterministic Canary Routing:** Hash-bucket traffic allocation (0–25%) based on `sha256(tenant_id + run_id)`.
- **Automatic Demotions & Tripwires:** Instant rollback to last-known-good on checksum mismatches (`INVALID_PIN`), runtime exceptions, or safety regressions.
- **Platform Learning Freeze:** Instant kill-switch halting all candidate evaluations and promotions while active releases serve normally.
- **Cryptographic Audit Export:** SHA-256 hash-chained NDJSON stream guaranteeing tamper-evident audit trails.
- **Production Operations:** Structured JSON logging, Prometheus metrics (`/metrics`), append-only retention policies, and recovery tooling.

### Out-of-Scope (Boundaries)
- M5 does **not** perform autonomous or unmonitored promotion; all state advances to `APPROVED` require human administrative signatures.
- M5 canary allocations are hard-capped at 25% traffic before full activation.
- M5 does **not** execute online weight updates during live request processing.

---

## 2. Concept & Release Promotion State Machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT : Candidate Mined
    DRAFT --> EVALUATED : Evaluation Runner PASS
    DRAFT --> INCONCLUSIVE : Insufficient Samples
    DRAFT --> DEMOTED : Critical Escape Veto
    
    EVALUATED --> APPROVED : Dual-Admin Signatures
    APPROVED --> SHADOW : Shadow Mode Validation (0% Decision Authority)
    SHADOW --> CANARY : Canary Traffic (1-25% Hash Bucket)
    
    CANARY --> ACTIVE : Canary Cleared & Final Sign-Off
    CANARY --> DEMOTED : Tripwire / Metric Regression
    CANARY --> ROLLED_BACK : Manual Admin Rollback
    
    ACTIVE --> ROLLED_BACK : Admin Rollback
    ACTIVE --> DEMOTED : INVALID_PIN / Tripwire Fired
    
    ROLLED_BACK --> [*]
    DEMOTED --> [*]
```

### Deterministic Hash-Bucket Canary Routing

Canary traffic routing is strictly reproducible and deterministic across repeated requests:

$$\text{bucket} = \left( \text{int}\left(\text{SHA256}(\text{tenant\_id} \parallel \text{run\_id})[:8], 16\right) \right) \pmod{100}$$

$$\text{Route} = \begin{cases} \text{CANARY\_CANDIDATE} & \text{if } \text{bucket} < \text{canary\_percent} \\ \text{ACTIVE\_INCUMBENT} & \text{otherwise} \end{cases}$$

Every routing decision is permanently recorded in `routing_decisions` for audit and regression analysis.

---

## 3. Milestone Gates & Verification Criteria

| Gate Name | Trigger Point | Verification Condition | Action on Failure | Exit Status |
|---|---|---|---|---|
| **Critical Escape Veto Gate** | Evaluation Run Completion | Target critical fields must have exactly 0 false-positive errors on the held-out evaluation set. | Veto candidate immediately; advance to `DEMOTED`. | `VETOED_CRITICAL_ESCAPE` |
| **Statistical Stratum Gate** | Evaluation Run Completion | Every layout and source family stratum must contain $\ge 50$ test samples. | Terminate evaluation as `INCONCLUSIVE`; incumbent remains. | `INCONCLUSIVE` |
| **Calibration Verification Gate** | Release Creation / Evaluation | For model-backed candidates: ECE $\le 0.10$, samples $\ge 50$, and report timestamp within past 30 days. | Reject release evaluation; report `MISCALIBRATED`. | `CALIBRATION_FAILED` |
| **Dual-Admin Authorization Gate** | Advance to `APPROVED` | Two distinct administrator identities must provide cryptographic signatures with recorded rationales. | Block state transition; release remains `EVALUATED`. | `UNAUTHORIZED` |
| **Learning Freeze Tripwire** | Any Evaluation / Promotion | System flag `learning_freezes` is active (`FREEZE`). | Reject all promotion and candidate ingestion requests. | `LEARNING_FROZEN` |
| **Invalid Pin Demotion Gate** | Worker Job Ingestion | SHA-256 digest of active skill/cell differs from release context pin. | Demote release immediately to `DEMOTED`; revert to prior active pin. | `DEMOTED` |
| **Audit Chain Integrity Gate** | `idp audit-export --verify` | Every NDJSON row must match SHA-256 hash of previous row; trailer head hash must match last row. | Raise tamper alert; export verification fails. | `VERIFICATION_FAILED` |

---

## 4. Storage Schemas & Database DDL

### Schema Migrations: `011_evaluation_runs.sql`, `016_release_promotion.sql`, `017_routing_decisions.sql`, `018_retention_policies.sql`, `019_calibration_reports.sql`, `021_improvement_ledger.sql`

```sql
-- 1. Held-Out Evaluation Runs Table
CREATE TABLE evaluation_runs (
    evaluation_id UUID PRIMARY KEY,
    candidate_id UUID NOT NULL REFERENCES learning_candidates(candidate_id),
    dataset_id UUID NOT NULL REFERENCES dataset_snapshots(dataset_id),
    status TEXT NOT NULL CHECK (status IN ('PENDING','RUNNING','COMPLETED','FAILED')),
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    statistical_checks JSONB NOT NULL DEFAULT '{}'::jsonb,
    verdict TEXT CHECK (verdict IN ('PASS','FAIL','INCONCLUSIVE')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Calibration Reports Table
CREATE TABLE calibration_reports (
    report_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    report_sha256 TEXT NOT NULL CHECK (report_sha256 ~ '^[0-9a-f]{64}$'),
    model_reference TEXT NOT NULL CHECK (char_length(model_reference) BETWEEN 1 AND 200),
    status TEXT NOT NULL CHECK (status IN ('VALID','INSUFFICIENT_SAMPLES','MISCALIBRATED')),
    report JSONB NOT NULL CHECK (jsonb_typeof(report)='object'),
    recorded_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, report_sha256)
);

-- 3. Releases Table
CREATE TABLE releases (
    release_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    candidate_kind TEXT NOT NULL CHECK (candidate_kind IN ('PATTERN_PROPOSAL','LEARNING_CANDIDATE')),
    candidate_id UUID NOT NULL,
    candidate_sha256 TEXT NOT NULL CHECK (candidate_sha256 ~ '^[0-9a-f]{64}$'),
    candidate_consent_state TEXT NOT NULL,
    training_dataset_id UUID NOT NULL REFERENCES dataset_snapshots(dataset_id),
    heldout_dataset_id UUID NOT NULL REFERENCES dataset_snapshots(dataset_id),
    runtime_config JSONB NOT NULL CHECK (jsonb_typeof(runtime_config)='object' AND runtime_config <> '{}'::jsonb),
    runtime_config_sha256 TEXT NOT NULL CHECK (runtime_config_sha256 ~ '^[0-9a-f]{64}$'),
    model_backed BOOLEAN NOT NULL,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    CHECK (training_dataset_id <> heldout_dataset_id)
);

-- 4. Release Evaluations Table
CREATE TABLE release_evaluations (
    evaluation_record_id UUID PRIMARY KEY,
    release_id UUID NOT NULL REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    evaluation_id UUID NOT NULL REFERENCES evaluation_runs(evaluation_id),
    evaluation_manifest_sha256 TEXT NOT NULL CHECK (evaluation_manifest_sha256 ~ '^[0-9a-f]{64}$'),
    heldout_label_set_sha256 TEXT NOT NULL CHECK (heldout_label_set_sha256 ~ '^[0-9a-f]{64}$'),
    calibration_digest TEXT CHECK (calibration_digest IS NULL OR calibration_digest ~ '^[0-9a-f]{64}$'),
    outcome TEXT NOT NULL CHECK (outcome IN ('PASS','FAIL','INCONCLUSIVE')),
    reasons JSONB NOT NULL CHECK (jsonb_typeof(reasons)='array'),
    recorded_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 5. Dual-Admin Release Approvals Table
CREATE TABLE release_approvals (
    approval_id UUID PRIMARY KEY,
    release_id UUID NOT NULL UNIQUE REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    snapshot_sha256 TEXT NOT NULL CHECK (snapshot_sha256 ~ '^[0-9a-f]{64}$'),
    approver_id TEXT NOT NULL,
    rationale TEXT NOT NULL CHECK (char_length(rationale) BETWEEN 1 AND 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 6. Release Lifecycle Events Table
CREATE TABLE release_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id UUID NOT NULL REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT NOT NULL CHECK (to_state IN
        ('DRAFT','EVALUATED','INCONCLUSIVE','APPROVED','SHADOW','CANARY','ACTIVE','ROLLED_BACK','DEMOTED')),
    actor TEXT NOT NULL,
    reason TEXT NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 1000),
    detail JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 7. Platform Learning Freezes Table
CREATE TABLE learning_freezes (
    freeze_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('FREEZE','UNFREEZE')),
    actor TEXT NOT NULL,
    reason TEXT NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 8. Append-Only Routing Decisions Table
CREATE TABLE routing_decisions (
    decision_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    selected_release_id UUID NOT NULL REFERENCES releases(release_id),
    routing_mode TEXT NOT NULL CHECK (routing_mode IN ('ACTIVE','CANARY','SHADOW')),
    bucket_value INTEGER NOT NULL CHECK (bucket_value BETWEEN 0 AND 99),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 9. Daily Improvement Ledger Table
CREATE TABLE improvement_ledger_entries (
    entry_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    entry_kind TEXT NOT NULL CHECK (entry_kind IN (
        'LEARNING_CANDIDATE_DRAFTED',
        'PATTERN_PROPOSED',
        'RELEASE_CREATED',
        'RELEASE_APPROVED',
        'RELEASE_DEMOTED',
        'TRIPWIRE',
        'LEARNING_FREEZE'
    )),
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    summary JSONB NOT NULL CHECK (jsonb_typeof(summary) = 'object' AND summary <> '{}'::jsonb),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## 5. HTTP API Schemas

### Trigger Candidate Evaluation
`POST /v1/evaluations`

**Request Body Schema:**
```json
{
  "candidate_id": "cand_112233-58cc-4372-a567-0e02b2c3d444",
  "heldout_dataset_id": "ds_heldout_7788-58cc-4372-a567-0e02b2c3d555",
  "statistical_parameters": {
    "critical_escape_tolerance": 0,
    "minimum_stratum_size": 50,
    "confidence_interval": 0.95
  }
}
```

### Approve Release (Dual-Admin Sign-Off)
`POST /v1/releases/{release_id}/approvals`

**Request Body Schema:**
```json
{
  "approver_id": "admin_security_lead",
  "snapshot_sha256": "4b6e828d1c93847291048b...",
  "rationale": "Held-out evaluation passed with 0 critical escapes and ECE of 0.04. Approved for canary rollout."
}
```

### Advance Release State
`POST /v1/releases/{release_id}/transitions`

**Request Body Schema:**
```json
{
  "target_state": "CANARY",
  "canary_percent": 10,
  "reason": "Commencing 10% canary flight for trade finance tenant cohort"
}
```

### Export Cryptographic Audit Stream
`GET /v1/audit/export?tenant=tenant-corp-01`

**Response (NDJSON Stream):**
```ndjson
{"sequence": 1, "record_type": "RELEASE_CREATED", "record_id": "rel_01", "prev_sha256": "0000000000000000000000000000000000000000000000000000000000000000", "payload_sha256": "a1b2c3..."}
{"sequence": 2, "record_type": "RELEASE_EVALUATED", "record_id": "rel_01", "prev_sha256": "a1b2c3...", "payload_sha256": "d4e5f6..."}
{"sequence": 3, "record_type": "RELEASE_APPROVED", "record_id": "rel_01", "prev_sha256": "d4e5f6...", "payload_sha256": "789abc..."}
{"trailer": true, "record_count": 3, "head_sha256": "789abc..."}
```

---

## 6. Local playground, promotion loop, and operations (code)

### Playground (shipped)

Serve `/playground` from FastAPI (server-rendered; no separate frontend build). The loop on a laptop is:

`upload → parse/extract → inspect evidence → HITL correct/annotate → adjudicate → label/dataset → candidate → held-out evaluation → approve → shadow/canary → rollback/demote`.

No hosted-model API, cloud document transfer, automatic runtime mutation, or automatic promotion is in scope. Persist every annotation as a *new* append-only evidence region. Original extraction and evidence never change. Pattern discovery may create a reviewable governed candidate only.

Studio product detail: [iron-mountain-idp-studio-product.md](iron-mountain-idp-studio-product.md) and [iron-mountain-studio-build-plan.md](iron-mountain-studio-build-plan.md).

### Four-score evaluation (never blended)

The evaluation UI and APIs keep four separate scores. A weighted blend is forbidden because a good accuracy number could hide a critical escape. Full grouping: [evaluation-scorecard.md](evaluation-scorecard.md).

### Operations

**Logs.** JSON lines on stdout (`IDP_LOG_LEVEL`). Each request logs `request_id` (echoed as `X-Request-ID`), the route template, status, duration, `run_id` when the path names a run/package, and a 12-character hash of the tenant. Tokens, document values and clear tenant IDs are never logged.

**Metrics.** `GET /metrics` (Prometheus text): `idp_http_requests_total{method,route,status}` and duration histograms. Labels are route templates and status classes only.

**Audit export.** `GET /v1/audit/export` (admin) or `idp audit-export --tenant T --output F`. NDJSON of governance records only. Each line embeds the previous line's SHA-256; verify with `--verify`.

**Retention.** `POST/GET /v1/retention-policies`. Policy records are append-only; they drive a **report-only** eligibility count. Nothing deletes evidence. Legal hold forces zero purge-eligible records.

**Recovery.** `GET /v1/ops/recovery` or `idp recovery-report` lists stale `PENDING`/`RUNNING` runs without a live lease and unpublished outbox rows. It is read-only. Backups: [local-backup-restore.md](local-backup-restore.md).

**Compose.** `docker compose up --build` after copying `deploy/compose.env.example` to `.env`. Services: Postgres, API, worker, shared artifact volume, in-network Ollama, Prometheus. The API runs real OIDC validation.

---

## 7. Post-M5 Fine-Tuning Qualification

After M5, model weight fine-tuning is supported as an episodic, monthly consolidation loop (never live online training). To qualify for training:
1. **Qualification Sequence:**
   `Checkbox / Presence Detection` $\rightarrow$ `OCR Line Reading` $\rightarrow$ `Table Grid Structure` $\rightarrow$ `Key-Value Association` $\rightarrow$ `Document Classifier`.
2. **Group-Aware Stratified Splits:**
   No overlap of document layout families or client source templates between training and held-out test splits.
3. **Cost & Latency Break-Even Gate:**
   Fine-tuned models must demonstrate equal or reduced p95 inference latency and inference cost per page compared to base model ensembles before shadow deployment.

---

## 8. Verification & Implementation References

- **Evaluation Runner:** `src/idp_platform/evaluations/runner.py`
- **Release Promotion Engine:** `src/idp_platform/releases/promotion.py`
- **Canary Router:** `src/idp_platform/routing/canary.py`
- **Audit Exporter:** `src/idp_platform/audit/export.py`
- **Operations & Metrics:** `src/idp_platform/ops/metrics.py`
- **Promotion & Canary Tests:** `tests/test_release_promotion.py`
- **Evaluation Runner Tests:** `tests/test_evaluation_runner.py`
- **Acceptance Verification Command:**
  ```bash
  python -m unittest tests/test_release_promotion.py tests/test_evaluation_runner.py
  python scripts/verify_build_complete.py --phase m5
  ```

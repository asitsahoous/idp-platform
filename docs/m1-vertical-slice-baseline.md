# Milestone M1: Vertical Slice Baseline & Unified Evidence Capture

> **In plain language:** M1 is the first working version. It handles one document type from start to finish, a Bill of Lading. It also starts saving every human correction in a clean, permanent format, so that feedback is usable later even though nothing learns from it yet.

Milestone M1 delivers the end-to-end extraction baseline for the platform's initial vertical slice—**Bill of Lading (`bill_of_lading/v1`)**—and introduces the unified, append-only **Learning Evidence Capture** protocol (`POST /v1/packages/{run_id}/learning-evidence`). It establishes the strict principle that human correction and audit evidence must be collected in a structured, immutable format from day one, even before downstream learning consumers exist.

---

## 1. Overview & Scope

### In-Scope
- **Vertical Slice Runtime:** Complete deterministic parse-to-extraction pipeline for Bill of Lading documents.
- **Contract-Bound Extraction:** Extraction schema (`schema.json`), business validation rules (`rules.md`), trap catalog (`traps.md`), and retry policy (`retry_policy.json`).
- **Unified Learning Evidence Capture:** `POST /v1/packages/{run_id}/learning-evidence` endpoint recording corrections, adjudications, and blind audits.
- **Review Gate & Acceptance States:** Explicit tracking of package outcomes (`AUTO_ACCEPTED`, `ACCEPTED_AFTER_REVIEW`, `REJECTED`, `EXCEPTION`).
- **Attempt Ledger:** Monotonic execution attempt tracking across retries and node failures.
- **Append-Only Evidence Store:** PostgreSQL table `learning_evidence_events` guarded by immutability triggers.

### Out-of-Scope (Boundaries)
- M1 evidence capture has **no** path to alter live prompts, rules, routes, or models.
- M1 does **not** generate training candidates, train models, or auto-tune parameters (deferred to M4/M5).
- M1 is single-document; it does **not** evaluate multi-document packet integrity (deferred to M3).

---

## 2. Concept & Architecture in Detail

```mermaid
flowchart TD
    Ingress[Document Intake] --> Parse[Parser Adapter / Gateway]
    Parse --> Extract[Extraction Node: Bill of Lading v1]
    Extract --> Validate[Schema Validation & Rule Checks]
    Validate --> ReviewDecision{Confidence & Rules Pass?}
    ReviewDecision -->|Yes| AutoAccept[Status: AUTO_ACCEPTED]
    ReviewDecision -->|No| ReviewRequired[Status: REVIEW_REQUIRED]
    
    ReviewRequired --> HITL[Human Reviewer Interface]
    HITL -->|Field Correction + Reason Code| EvidenceAPI[POST /v1/packages/{run_id}/learning-evidence]
    EvidenceAPI --> EvidenceStore[(learning_evidence_events Table)]
    EvidenceStore -.->|No Live Feedback| Blocked[Learning Plane Inactive]
```

### Core Invariants

1. **Capture Before Consumption:**
   Correction and blind audit data must be captured immediately with complete metadata (source page, normalized bounding boxes, reviewer identity, reason codes, consent state). Early capture prevents unstructured feedback or unrecorded reviewer interventions from being lost.

2. **No Automatic Runtime Feedback Loop:**
   Writing an evidence event appends a `LEARNING_EVIDENCE_CAPTURED` event to the package's execution history, but has zero write authority over active schemas, routing profiles, or prompts.

3. **Controlled Reason Taxonomy:**
   Reviewers cannot supply free-form arbitrary error strings as the sole classification. Reason codes are strictly validated against a governed enum:
   `GEOMETRY`, `OCR`, `RECOGNITION`, `SEMANTIC_INTERPRETATION`, `NORMALIZATION`, `MISSING_VALUE`, `UNSUPPORTED_VALUE`, `SOURCE_DOCUMENT_ERROR`, `REVIEWER_PREFERENCE`.

4. **Normalized Evidence Coordinates:**
   Evidence regions use normalized polygon coordinates `[0.0, 1.0]` referencing 1-based source pages, guaranteeing device and resolution independence.

---

## 3. Milestone Gates & Verification Criteria

| Gate Name | Trigger Point | Verification Condition | Action on Failure | Exit Status |
|---|---|---|---|---|
| **Schema Validation Gate** | Node: Validate Extraction | Extracted fields conform strictly to `schema.json` types, formats, and requiredness. | Mark field as invalid; trigger review gate. | `REVIEW_REQUIRED` |
| **Deterministic Rule Gate** | Node: Business Validation | Execute checks in `rules.md` (e.g. shipper name present, container count matches goods description). | Flag rule discrepancy; record in attempt ledger. | `EXCEPTION` |
| **Evidence Schema Gate** | `POST /v1/packages/{run_id}/learning-evidence` | Validate payload against `LearningEvidenceEvent` schema (valid reason code, positive 1-based page, valid consent enum). | Reject with HTTP `422 Unprocessable Entity`. | `INVALID_EVIDENCE` |
| **Tenant Isolation Gate** | Evidence Ingestion | Verify that `tenant_id` in token matches `package_runs.tenant_id`. | Reject with HTTP `403 Forbidden`. | `TENANT_MISMATCH` |
| **Evidence Immutability Gate** | Any database update | PostgreSQL trigger `learning_evidence_events_no_update` fires on any `UPDATE` or `DELETE`. | Abort database transaction with `'learning_evidence_events is append-only'`. | `TRANSACTION_ABORTED` |

---

## 4. Skill Files & Directory Structure

```
src/idp_platform/domains/trade_finance/bill_of_lading/v1/
├── CHANGELOG.md                        # Version history and governed updates
├── README.md                           # Domain and usage overview
├── SKILL.md                            # High-level domain extraction instructions
├── element_contract.json               # Element kind bindings for Bill of Lading fields
├── errors.md                           # Historical error catalog and known failure modes
├── fixture_expected_extraction.json    # Golden output fixture for deterministic testing
├── fixture_parse_artifact.json         # Raw parser input fixture for offline tests
├── retry_policy.json                   # Retry parameters and backoff configuration
├── routing_policy.provisional.json     # Provisional routing weights
├── routing_profile.json                # Pinned model and complexity routing profile
├── rules.md                            # Business validation rules and constraints
├── schema.json                         # JSON schema defining all target fields
└── traps.md                            # Edge cases, visual ambiguities, false-positive traps
```

### Sample: `schema.json` (Bill of Lading Field Definitions)
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BillOfLadingV1",
  "type": "object",
  "required": ["bill_of_lading_number", "shipper", "consignee", "port_of_loading", "port_of_discharge"],
  "properties": {
    "bill_of_lading_number": { "type": "string", "minLength": 1 },
    "shipper": {
      "type": "object",
      "required": ["name"],
      "properties": {
        "name": { "type": "string" },
        "address": { "type": "string" }
      }
    },
    "consignee": {
      "type": "object",
      "required": ["name"],
      "properties": {
        "name": { "type": "string" },
        "address": { "type": "string" }
      }
    },
    "port_of_loading": { "type": "string" },
    "port_of_discharge": { "type": "string" },
    "vessel_name": { "type": "string" },
    "voyage_number": { "type": "string" },
    "gross_weight_kg": { "type": "number", "minimum": 0 },
    "container_numbers": {
      "type": "array",
      "items": { "type": "string", "pattern": "^[A-Z]{4}[0-9]{7}$" }
    }
  }
}
```

---

## 5. Storage Schemas & Database DDL

### Schema Migrations: `004_learning_evidence.sql`, `005_review_gate.sql`, `006_attempt_ledger.sql`

```sql
-- 1. Learning Evidence Events Table
CREATE TABLE learning_evidence_events (
    evidence_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    event_schema_version TEXT NOT NULL DEFAULT '1',
    event_kind TEXT NOT NULL CHECK (event_kind IN ('CORRECTION','ADJUDICATION','BLIND_AUDIT')),
    document_id TEXT NOT NULL,
    field_id TEXT,
    element_type TEXT,
    layout_family TEXT,
    source_family TEXT,
    original_value JSONB,
    corrected_value JSONB,
    value_kind TEXT NOT NULL CHECK (value_kind IN ('SOURCE_TRUTH','BUSINESS_NORMALIZED','REVIEWER_DISPOSITION')),
    reason_code TEXT NOT NULL CHECK (reason_code IN (
        'GEOMETRY','OCR','RECOGNITION','SEMANTIC_INTERPRETATION','NORMALIZATION',
        'MISSING_VALUE','UNSUPPORTED_VALUE','SOURCE_DOCUMENT_ERROR','REVIEWER_PREFERENCE'
    )),
    exception_trigger TEXT NOT NULL,
    source_page INTEGER CHECK (source_page IS NULL OR source_page > 0),
    evidence_regions JSONB NOT NULL DEFAULT '[]'::jsonb,
    crop_artifact JSONB,
    reviewer_id TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL,
    adjudication_status TEXT NOT NULL CHECK (adjudication_status IN (
        'PENDING','GOLD','REVIEWED','WEAK','EXCLUDED','CONFLICTED'
    )),
    consent_state TEXT NOT NULL CHECK (consent_state IN (
        'EVALUATION_AND_CALIBRATION_ONLY','TENANT_TRAINING_ALLOWED',
        'PLATFORM_ELEMENT_TRAINING_ALLOWED','REVOKED'
    )),
    permission_scope JSONB NOT NULL,
    provenance JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX learning_evidence_run_idx
    ON learning_evidence_events (run_id, created_at);

CREATE INDEX learning_evidence_candidate_input_idx
    ON learning_evidence_events (tenant_id, event_kind, adjudication_status, created_at);

-- Immutability Enforcement
CREATE OR REPLACE FUNCTION reject_learning_evidence_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'learning_evidence_events is append-only';
END;
$$;

CREATE TRIGGER learning_evidence_events_no_update
    BEFORE UPDATE OR DELETE ON learning_evidence_events
    FOR EACH ROW EXECUTE FUNCTION reject_learning_evidence_mutation();

-- 2. Review Gate Records Table
CREATE TABLE review_gate_records (
    gate_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    tenant_id TEXT NOT NULL,
    acceptance_state TEXT NOT NULL CHECK (acceptance_state IN ('AUTO_ACCEPTED','ACCEPTED_AFTER_REVIEW','REJECTED','EXCEPTION')),
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    rule_discrepancies JSONB NOT NULL DEFAULT '[]'::jsonb
);

-- 3. Attempt Ledger Table
CREATE TABLE attempt_ledger (
    attempt_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    attempt_number INTEGER NOT NULL,
    node_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('SUCCESS','FAILURE','RETRYING')),
    error_detail TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);
```

---

## 6. HTTP API Schemas

### Record Learning Evidence
`POST /v1/packages/{run_id}/learning-evidence`

**Headers:**
- `Idempotency-Key: <UUID | String>` (Required)
- `Authorization: Bearer <token>`
- `Content-Type: application/json`

**Request Body Schema:**
```json
{
  "evidence_id": "e47ac10b-58cc-4372-a567-0e02b2c3d999",
  "tenant_id": "tenant-corp-01",
  "document_id": "doc_bl_001",
  "event_kind": "CORRECTION",
  "field_id": "bill_of_lading_number",
  "element_type": "Text",
  "layout_family": "standard_ocean_bill",
  "source_family": "scanned_pdf",
  "original_value": "MEDU123456",
  "corrected_value": "MEDU1234567",
  "value_kind": "SOURCE_TRUTH",
  "reason_code": "OCR",
  "exception_trigger": "CONFIDENCE_BELOW_THRESHOLD",
  "source_page": 1,
  "evidence_regions": [
    {
      "page": 1,
      "polygon": [[0.75, 0.05], [0.92, 0.05], [0.92, 0.08], [0.75, 0.08]],
      "confidence": 0.65
    }
  ],
  "reviewer_id": "usr_review_42",
  "reviewed_at": "2026-11-12T14:15:00Z",
  "adjudication_status": "PENDING",
  "consent_state": "TENANT_TRAINING_ALLOWED",
  "permission_scope": {
    "data_classification": "confidential_commercial",
    "export_permitted": true
  },
  "provenance": {
    "client": "idp_studio_web",
    "session_id": "sess_882910"
  }
}
```

**Response (201 Created):**
```json
{
  "status": "CAPTURED",
  "evidence_id": "e47ac10b-58cc-4372-a567-0e02b2c3d999",
  "run_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "created_at": "2026-11-12T14:15:02Z"
}
```

---

## 7. Verification & Implementation References

- **Package Run Baseline Tests:** `tests/test_trade_finance_baseline.py`
- **Evidence Capture Tests:** `tests/test_learning_evidence.py`
- **Domain Extraction Engine:** `src/idp_platform/domains/trade_finance/bill_of_lading/`
- **Acceptance Verification Command:**
  ```bash
  python -m unittest tests/test_learning_evidence.py
  python scripts/verify_build_complete.py --phase m1
  ```

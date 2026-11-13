# Milestone M4: Field Review, Adjudication Flywheel, Dataset Snapshots & Candidate Foundation

> **In plain language:** M4 turns human feedback into trusted learning material. Reviewers check and fix extracted fields in a review screen. Admins then decide which fixes are reliable. The reliable ones become training examples, and suggested improvements are saved as drafts only. Nothing goes live from this phase.

This is the **single M4 specification**. Former increment notes (`m4-field-review.md`, `m4-label-datasets.md`, `m4-candidate-foundation.md`, `m4-oidc-authorization.md`) are merged into [section 6](#6-review-surface-labels-candidates-and-oidc-code).

Milestone M4 establishes the transition from raw human feedback into governed learning assets. It delivers the **Human-in-the-Loop (HITL) Field Review Queue**, **Administrative Quality Adjudication**, the **Immutable Label Flywheel**, **Deterministic Dataset Snapshots**, and the **Learning Candidate Foundation**.

---

## 1. Overview & Scope

### In-Scope
- **Field Occurrence Tracking:** Tying document fields to parser-grounded coordinates and original model proposals.
- **Reviewer Decision Recording:** Signed human reviewer actions (`ACCEPT`, `CORRECT`, `ABSTAIN`, `ESCALATE`) with mandatory controlled reason codes.
- **Administrative Adjudication:** Senior administrative qualification into quality tiers (`GOLD`, `REVIEWED`, `WEAK`, `EXCLUDED`, `CONFLICTED`).
- **Immutable Label Flywheel:** Creating permanent `learning_labels` exclusively from `CORRECT` decisions adjudicated as `GOLD` or `REVIEWED`.
- **Deterministic Dataset Snapshots:** Grouping labels into versioned datasets where `label_set_sha256` is computed over sorted label IDs for absolute reproducibility.
- **Tenant Consent & Data Governance:** Strict enforcement of tenant training permissions (`EVALUATION_AND_CALIBRATION_ONLY`, `TENANT_TRAINING_ALLOWED`, `PLATFORM_ELEMENT_TRAINING_ALLOWED`, `REVOKED`).
- **Learning Candidate Foundation:** Mining immutable `DRAFT` candidates across three scopes: `ELEMENT_SKILL`, `TYPE_ELEMENT_CELL`, and `DOCUMENT_TYPE`.
- **Pattern Memory Proposals:** Aggregating recurring reviewer corrections into candidate pattern rules without direct runtime alteration.

### Out-of-Scope (Boundaries)
- M4 candidates are strictly `DRAFT` data records; the candidate API has **no** write authority over active runtime skills, cells, prompts, or weights.
- M4 does **not** evaluate candidates against held-out test sets or promote them to serving (deferred to M5).
- M4 does **not** automatically train models or execute background gradient descent.

---

## 2. Concept & The Label Flywheel

```mermaid
flowchart TD
    Run[Package Run with Exception / Review Required] --> Occurrence[Record Field Occurrence with Evidence Box]
    Occurrence --> ReviewQueue[HITL Review Queue: /review/packages/{run_id}]
    
    ReviewQueue --> ReviewerDecision{Reviewer Action}
    ReviewerDecision -->|ACCEPT| StoredAccept[Stored Decision: ACCEPT]
    ReviewerDecision -->|ABSTAIN / ESCALATE| StoredEscalate[Stored Decision: ESCALATE]
    ReviewerDecision -->|CORRECT + Reason Code| StoredCorrect[Stored Decision: CORRECT]
    
    StoredCorrect --> AdjudicationQueue[Admin Quality Adjudication]
    AdjudicationQueue --> AdjTier{Adjudicator Tier}
    AdjTier -->|WEAK / EXCLUDED / CONFLICTED| NonLabel[Rejected from Flywheel]
    AdjTier -->|GOLD / REVIEWED| QualifiedLabel[Create Immutable Learning Label]
    
    QualifiedLabel --> DatasetSnapshots[Group into Dataset Snapshot]
    DatasetSnapshots --> SortedHash[Compute Sorted label_set_sha256]
    
    SortedHash --> ConsentCheck{Tenant Training Consent?}
    ConsentCheck -->|Tenant Only| CellCandidate[Draft Type-Element Cell Candidate]
    ConsentCheck -->|Platform Allowed| SkillCandidate[Draft Platform Element Skill Candidate]
    ConsentCheck -->|Eval Only| EvalDataset[Held-Out Evaluation Bank Only]
```

### The Three Learning Scopes

1. **Platform Element Candidates (`ELEMENT_SKILL`):**
   - Derived from generic perceptual failures (e.g. table border segmentation).
   - Requires `PLATFORM_ELEMENT_TRAINING_ALLOWED` consent.
   - Strictly stripped of tenant identifiers, customer text, and document type names.

2. **Type-by-Element Cell Candidates (`TYPE_ELEMENT_CELL`):**
   - Derived from document-type specific guidance (e.g. column header aliases for Bill of Lading).
   - Bound permanently to the document type of the originating run.
   - Requires `TENANT_TRAINING_ALLOWED` consent.

3. **Document Type Candidates (`DOCUMENT_TYPE`):**
   - Proposed schema additions, normalization rules, or field constraints.
   - Bound to tenant taxonomy and specific document contracts.

---

## 3. Milestone Gates & Verification Criteria

| Gate Name | Trigger Point | Verification Condition | Action on Failure | Exit Status |
|---|---|---|---|---|
| **Adjudication Eligibility Gate** | Label Creation | Decision must be `CORRECT` and adjudication status must be `GOLD` or `REVIEWED`. `ACCEPT`, `ABSTAIN`, and `WEAK` are barred. | Refuse label generation; return error. | `INELIGIBLE_FOR_LABEL` |
| **Dataset Determinism Gate** | Snapshot Creation | Label IDs must be lexicographically sorted before computing `label_set_sha256`. | Reject snapshot if hash does not match computed digest. | `NON_DETERMINISTIC_HASH` |
| **Tenant Consent Gate** | Candidate Mining | Verify evidence consent state matches candidate scope (`TENANT_TRAINING_ALLOWED` or `PLATFORM_ELEMENT_TRAINING_ALLOWED`). | Exclude evidence from candidate dataset; log consent block. | `CONSENT_REVOKED` |
| **Cross-Type Pollution Gate** | Cell Candidate Generation | Evidence originating from document type A cannot be assigned to generate or update a cell for document type B. | Reject candidate generation with HTTP `400 Bad Request`. | `CROSS_TYPE_VIOLATION` |
| **Draft Immutability Gate** | Candidate Storage | All newly mined candidates must be saved with status `DRAFT`. Direct assignment of `ACTIVE` or `APPROVED` is forbidden. | Database check constraint blocks write. | `ILLEGAL_STATE_TRANSITION` |

---

## 4. Storage Schemas & Database DDL

### Schema Migrations: `009_learning_candidates.sql`, `012_field_review.sql`, `013_learning_labels_datasets.sql`, `015_pattern_memory.sql`

```sql
-- 1. Field Occurrences Table
CREATE TABLE field_occurrences (
    occurrence_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    document_id TEXT NOT NULL,
    field_id TEXT NOT NULL,
    element_type TEXT NOT NULL,
    original_value JSONB,
    evidence_regions JSONB NOT NULL CHECK (jsonb_typeof(evidence_regions)='array' AND jsonb_array_length(evidence_regions)>0),
    provenance JSONB NOT NULL CHECK (jsonb_typeof(provenance)='object' AND provenance <> '{}'::jsonb),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

-- 2. Field Review Decisions Table
CREATE TABLE field_review_decisions (
    field_decision_id UUID PRIMARY KEY,
    occurrence_id UUID NOT NULL REFERENCES field_occurrences(occurrence_id),
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('ACCEPT','CORRECT','ABSTAIN','ESCALATE')),
    corrected_value JSONB,
    reason_code TEXT NOT NULL,
    reviewer_id TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    CHECK ((action='CORRECT' AND corrected_value IS NOT NULL) OR (action<>'CORRECT' AND corrected_value IS NULL))
);

-- 3. Field Adjudications Table
CREATE TABLE field_adjudications (
    adjudication_id UUID PRIMARY KEY,
    field_decision_id UUID NOT NULL REFERENCES field_review_decisions(field_decision_id),
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('GOLD','REVIEWED','WEAK','EXCLUDED','CONFLICTED')),
    adjudicator_id TEXT NOT NULL,
    rationale_code TEXT NOT NULL,
    adjudicated_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

-- 4. Learning Labels Table
CREATE TABLE learning_labels (
    label_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    adjudication_id UUID NOT NULL REFERENCES field_adjudications(adjudication_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    label_value JSONB NOT NULL,
    label_schema_version TEXT NOT NULL,
    lineage JSONB NOT NULL CHECK (jsonb_typeof(lineage)='object' AND lineage <> '{}'::jsonb),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, adjudication_id)
);

-- 5. Dataset Snapshots Table
CREATE TABLE dataset_snapshots (
    dataset_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    dataset_name TEXT NOT NULL,
    label_ids JSONB NOT NULL CHECK (jsonb_typeof(label_ids)='array' AND jsonb_array_length(label_ids)>0),
    label_set_sha256 TEXT NOT NULL CHECK (label_set_sha256 ~ '^[0-9a-f]{64}$'),
    manifest JSONB NOT NULL CHECK (jsonb_typeof(manifest)='object' AND manifest <> '{}'::jsonb),
    status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status='DRAFT'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, dataset_name, label_set_sha256)
);

-- 6. Learning Candidates Table
CREATE TABLE learning_candidates (
    candidate_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    candidate_kind TEXT NOT NULL CHECK (candidate_kind IN ('ELEMENT_SKILL','TYPE_ELEMENT_CELL','DOCUMENT_TYPE')),
    element_kind TEXT,
    document_type_id TEXT,
    dataset_id UUID NOT NULL REFERENCES dataset_snapshots(dataset_id),
    proposed_artifact JSONB NOT NULL,
    artifact_sha256 TEXT NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
    status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status='DRAFT'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## 5. HTTP API Schemas

### Submit Field Correction Decision
`POST /v1/review/packages/{run_id}/decisions`

**Request Body Schema:**
```json
{
  "occurrence_id": "occ_11223344-58cc-4372-a567-0e02b2c3d111",
  "action": "CORRECT",
  "corrected_value": {
    "bill_of_lading_number": "MSCU9876543"
  },
  "reason_code": "OCR",
  "notes": "Digit 8 was misrecognized as 0 by legacy model"
}
```

### Adjudicate Review Decision
`POST /v1/adjudications`

**Request Body Schema:**
```json
{
  "field_decision_id": "dec_99887766-58cc-4372-a567-0e02b2c3d222",
  "status": "GOLD",
  "rationale_code": "VERIFIED_AGAINST_SOURCE_IMAGE",
  "adjudicator_id": "usr_senior_admin_09"
}
```

### Create Dataset Snapshot
`POST /v1/datasets/snapshots`

**Request Body Schema:**
```json
{
  "dataset_name": "bol_container_table_gold_2026_q4",
  "label_ids": [
    "lbl_01a2b3c4-58cc-4372-a567-0e02b2c3d111",
    "lbl_02a2b3c4-58cc-4372-a567-0e02b2c3d222",
    "lbl_03a2b3c4-58cc-4372-a567-0e02b2c3d333"
  ],
  "manifest": {
    "sector": "trade_finance",
    "document_type": "bill_of_lading",
    "element_kind": "Table",
    "split_strategy": "stratified_by_layout"
  }
}
```

**Response (201 Created):**
```json
{
  "dataset_id": "ds_77889900-58cc-4372-a567-0e02b2c3d444",
  "dataset_name": "bol_container_table_gold_2026_q4",
  "label_count": 3,
  "label_set_sha256": "5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8",
  "status": "DRAFT",
  "created_at": "2026-11-12T15:00:00Z"
}
```

---

## 6. Review surface, labels, candidates, and OIDC (code)

### Review plane

Three separate append-only facts:

1. A field occurrence ties a document field to its original value and one or more parser-grounded regions.
2. A signed reviewer records an `ACCEPT`, `CORRECT`, `ABSTAIN`, or `ESCALATE` decision. Only `CORRECT` can contain a corrected value.
3. A signed admin records a later quality adjudication (`GOLD`, `REVIEWED`, `WEAK`, `EXCLUDED`, or `CONFLICTED`).

Every write is tenant scoped, idempotency keyed, and append-only. Reviewer and adjudicator identities come from verified OIDC `sub` claims; request bodies cannot select them. The review surface is server-rendered at `/review/packages/{run_id}` and `/playground`. It only displays stored, evidence-addressed records; all writes remain authenticated API calls. Neither a correction nor an adjudication modifies a live rule, prompt, model, route, skill, or type×element cell.

### Labels and dataset snapshots

`learning_labels` stores an immutable label only after an adjudicated field correction. The repository accepts `GOLD` and `REVIEWED` corrections only. Each label persists the source run, field occurrence, evidence regions, element type, and adjudication ID.

`dataset_snapshots` stores a tenant-scoped, append-only `DRAFT` membership set. Its SHA-256 pin is computed over sorted label IDs, so membership—not submission order—is reproducible. Creating a dataset does not imply evaluation eligibility or deployment.

### Candidate drafts

Candidate snapshots are immutable `DRAFT` records, not executable runtime configuration. They can be created only from stored evidence that is a GOLD correction or adjudication, explicitly grants `candidate_generation`, matches the requested element kind, and has the required training consent.

Type-by-element cell candidates are bound to the document type of the evidence's originating package run. A request cannot redirect one document type's correction to another type. Platform element candidates require platform-element-training consent and cannot name a document type.

The candidate API has only create and tenant-scoped list operations. There is no endpoint to edit a candidate, write an active skill/cell, alter prompts or routes, train a model, or promote a candidate.

### OIDC identity and authorization

Every `/v1/` request is authenticated before routing. The only tenant authority is the validated JWT `tenant_id` claim. `X-Tenant-ID` is not a route parameter and cannot change the request scope.

The verifier requires `exp`, `iss`, `aud`, `sub`, and `tenant_id`. In normal operation, configure exactly one asymmetric trust source:

- `IDP_OIDC_PUBLIC_KEY_PEM` for a pinned RS256 public key; or
- `IDP_OIDC_JWKS_URL` for an RS256 OIDC JWKS endpoint.

`IDP_OIDC_TEST_MODE=true` is solely for local/test environments and requires `IDP_OIDC_HS256_TEST_KEY`; it is rejected in any other environment. The `mint_local_test_token` helper exists for deterministic development and test issuance, not as a production issuer.

Corrections, review decisions, and candidate actions require a signed `reviewer` or `admin` role. Learning consent and candidate-generation permission are projected from the signed `consent` and `permissions` claims. Validation covers invalid issuer, audience, signature, missing bearer token, role denial, authenticated cross-tenant denial, and forged tenant-header invariance.

---

## 7. Verification & Implementation References

- **Field Review Service:** `src/idp_platform/review/service.py`
- **Adjudication Engine:** `src/idp_platform/review/adjudication.py`
- **Dataset Snapshot Manager:** `src/idp_platform/learning/datasets.py`
- **Candidate Generator:** `src/idp_platform/learning/candidates.py`
- **Review / OIDC tests:** `tests/test_field_review.py`, `tests/test_oidc_jwks_and_compose.py`, `tests/test_auth.py`
- **Dataset Snapshot Unit Tests:** `tests/test_learning_datasets.py`
- **Acceptance Verification Command:**
  ```bash
  python -m unittest tests/test_field_review.py tests/test_learning_datasets.py
  python scripts/verify_build_complete.py --phase m4
  ```

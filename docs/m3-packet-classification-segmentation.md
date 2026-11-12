# Milestone M3: Multi-Document Packets, Pre-Extraction Stages & Cross-Document Verification

> **In plain language:** M3 handles real shipment bundles, where one file contains several documents. It records what type each part is and which page numbers it covers, then checks that the parts agree with each other, such as an invoice amount matching a letter of credit.

Milestone M3 expands the IDP platform from isolated single-document processing to **Multi-Document Packet Orchestration**. It introduces explicit, immutable pre-extraction stage records for **Classification** and **Segmentation**, establishes rigorous 1-based page index preservation, and delivers **Cross-Document Verification** (such as Letter of Credit consistency checks).

---

## 1. Overview & Scope

### In-Scope
- **Multi-Document Packet Foundation:** Packet lifecycle management (`packets`, `packet_documents`, `packet_events`).
- **Explicit Pre-Extraction Stages:** Append-only stage records for `CLASSIFICATION` and `SEGMENTATION` with governed dispositions: `KNOWN`, `UNKNOWN`, `AMBIGUOUS`, `FAILED`, `INCOMPLETE`.
- **1-Based Original Page Invariant:** Physical source page indices (`original_pages`) are strictly preserved across document splitting and linking—never renumbered to `[1..N]`.
- **Deterministic Stage Rollup:** Hierarchical status rollup enforcing strict precedence: Classification precedes Segmentation, which precedes Extraction Package completion.
- **Packet Completeness Verification:** Automatic computation of packet readiness (`INCOMPLETE` → `READY_FOR_VERIFICATION`).
- **Cross-Document Discrepancy Engine:** Set-scoped rule evaluation comparing field values across multiple documents (e.g., verifying that the Invoice total matches the Letter of Credit amount).
- **Separation of Concerns in Learning Loop:** Clear attribution separating classification errors (taxonomy/markers), segmentation errors (physical page bounds), and cross-document discrepancies (business reconciliation).

### Out-of-Scope (Boundaries)
- M3 stage records do **not** directly execute classification models or PDF splitters in the transaction (they record durable stage declarations).
- Cross-document comparison findings do **not** mutate deterministic packet rules or extraction schemas.
- M3 does **not** perform field review or adjudication (deferred to M4).

---

## 2. Concept & Architecture in Detail

```mermaid
flowchart TD
    subgraph MultiDocPacket[Multi-Document Packet Intake]
        Doc1[Physical Document 1: Pages 1-3]
        Doc2[Physical Document 2: Pages 4-8]
    end

    MultiDocPacket --> StageReg[Register Packet Documents with 1-based Pages]

    subgraph StagePipeline[Pre-Extraction Stage Pipeline]
        ClassStage[Stage: CLASSIFICATION]
        ClassStage -->|KNOWN / UNKNOWN / AMBIGUOUS| SegStage[Stage: SEGMENTATION]
        SegStage -->|KNOWN / FAILED / INCOMPLETE| ExtractRun[Stage: EXTRACTION]
    end

    StageReg --> ClassStage
    
    subgraph RollupEngine[Rollup & Completeness Engine]
        PrecedenceCheck[Strict Precedence Check: Class -> Seg -> Extract]
        CompletenessCheck{All Required Documents Resolved & Accepted?}
        PrecedenceCheck --> CompletenessCheck
        CompletenessCheck -->|Yes| Ready[READY_FOR_VERIFICATION]
        CompletenessCheck -->|No| Incomplete[INCOMPLETE]
    end

    ExtractRun --> PrecedenceCheck

    subgraph CrossDocEngine[Cross-Document Verification Engine]
        Ready --> LC_Rules[Execute LC Comparison Rules]
        LC_Rules --> Findings[Record Packet Comparison Findings]
    end
```

### 1-Based Original Page Preservation

When a composite PDF (e.g., 20 pages) contains multiple logical documents, logical document registration preserves the physical artifact reference and exact 1-based page indices:
- **Logical Document A (Bill of Lading):** `original_pages = [1, 2]`
- **Logical Document B (Commercial Invoice):** `original_pages = [3, 4, 5]`
- **Logical Document C (Certificate of Origin):** `original_pages = [6]`

If Document B is segmented, its `resolved_pages` must match `[3, 4, 5]`. Pages are **never re-indexed** as `[1, 2, 3]`. This guarantees reproducible evidence cropping and forensic auditability back to the original uploaded artifact.

### Stage Rollup Precedence Hierarchy

Document rollup status is evaluated in strict pipeline order:
1. **Classification Evaluation:**
   - Missing record → `RECEIVED`
   - Outcome `FAILED` → `FAILED`
   - Outcome `UNKNOWN`, `AMBIGUOUS`, or `INCOMPLETE` → `CLASSIFICATION_EXCEPTION`
   - Selected type conflicts with linked extraction run → `CLASSIFICATION_EXCEPTION`
2. **Segmentation Evaluation (Evaluated only if Classification is `KNOWN` and matching):**
   - Missing record → `RECEIVED`
   - Outcome `FAILED` → `FAILED`
   - Outcome `UNKNOWN`, `AMBIGUOUS`, or `INCOMPLETE` → `SEGMENTATION_EXCEPTION`
3. **Package Extraction Evaluation (Evaluated only if both stages are `KNOWN`):**
   - Package failed or version blocked → `FAILED`
   - Package accepted (`AUTO_ACCEPTED` or `ACCEPTED_AFTER_REVIEW`) → `COMPLETED`
   - Package rejected or exceptioned → `FAILED`
   - Any other processing state → `PROCESSING`

---

## 3. Milestone Gates & Verification Criteria

| Gate Name | Trigger Point | Verification Condition | Action on Failure | Exit Status |
|---|---|---|---|---|
| **Identity Immutability Gate** | Database Trigger | `packet_documents` identity (artifact, pages, tenant, sector) cannot be modified after registration. | Database trigger raises `'packet document identity is immutable'`. | `TRANSACTION_ABORTED` |
| **Classification Ambiguity Gate** | Stage Record Append | If disposition is `AMBIGUOUS`, payload must specify at least two distinct `candidate_document_types`. | Database constraint fails; HTTP `422 Unprocessable Entity`. | `INVALID_STAGE_RECORD` |
| **Segmentation Page Match Gate** | Stage Record Append | If segmentation disposition is `KNOWN`, `resolved_pages` must be non-empty and strictly equal `original_pages`. | Reject stage record; database check constraint violated. | `INVALID_PAGE_BOUNDS` |
| **Packet Completeness Gate** | Packet Verification Request | All mandatory document types for the sector must be present, classified, segmented, and extraction-accepted. | Keep packet in `INCOMPLETE`; reject verification execution. | `INCOMPLETE` |
| **Stage Rollup Precedence Gate** | Document Status Read | A downstream extraction failure cannot mask an upstream classification or segmentation failure. | Rollup status reports earliest failed stage. | `CLASSIFICATION_EXCEPTION` or `SEGMENTATION_EXCEPTION` |
| **Readiness Invalidation Gate** | Document Stage / Link Event | Any new document attachment or stage update on a `READY_FOR_VERIFICATION` packet automatically invalidates readiness. | Reset packet status to `INCOMPLETE`; emit `PACKET_READINESS_INVALIDATED`. | `INCOMPLETE` |

---

## 4. Storage Schemas & Database DDL

### Schema Migrations: `007_packet_foundation.sql`, `008_document_stage_records.sql`, `010_packet_comparison_findings.sql`

```sql
-- 1. Multi-Document Packets Table
CREATE TABLE packets (
    packet_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sector_id TEXT NOT NULL,
    packet_status TEXT NOT NULL CHECK (packet_status IN ('OPEN','PROCESSING','READY_FOR_VERIFICATION','COMPLETED','FAILED')),
    completeness_state TEXT NOT NULL CHECK (completeness_state IN ('INCOMPLETE','READY_FOR_VERIFICATION')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Packet Documents Table (Preserving Physical 1-Based Pages)
CREATE TABLE packet_documents (
    packet_document_id UUID PRIMARY KEY,
    packet_id UUID NOT NULL REFERENCES packets(packet_id),
    source_artifact JSONB NOT NULL,
    original_pages INTEGER[] NOT NULL DEFAULT '{}',
    document_type_id TEXT,
    run_id UUID REFERENCES package_runs(run_id),
    provenance JSONB NOT NULL,
    idempotency_key TEXT,
    request_digest TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (packet_id, idempotency_key)
);

-- 3. Append-Only Document Stage Records Table
CREATE TABLE document_stage_records (
    stage_record_id UUID PRIMARY KEY,
    sequence BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
    packet_document_id UUID NOT NULL REFERENCES packet_documents(packet_document_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    stage TEXT NOT NULL CHECK (stage IN ('CLASSIFICATION','SEGMENTATION')),
    disposition TEXT NOT NULL CHECK (disposition IN ('KNOWN','UNKNOWN','AMBIGUOUS','FAILED','INCOMPLETE')),
    source_artifact JSONB NOT NULL,
    original_pages INTEGER[] NOT NULL,
    document_type_id TEXT,
    candidate_document_types TEXT[] NOT NULL DEFAULT '{}',
    resolved_pages INTEGER[] NOT NULL DEFAULT '{}',
    reason_code TEXT,
    provenance JSONB NOT NULL CHECK (jsonb_typeof(provenance)='object' AND provenance <> '{}'::jsonb),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (packet_document_id, idempotency_key),
    CHECK (disposition='KNOWN' OR (reason_code IS NOT NULL AND length(trim(reason_code)) > 0)),
    CHECK (
        (stage='CLASSIFICATION' AND cardinality(resolved_pages)=0
          AND ((disposition='KNOWN' AND document_type_id IS NOT NULL AND cardinality(candidate_document_types)=0)
            OR (disposition<>'KNOWN' AND document_type_id IS NULL)))
        OR
        (stage='SEGMENTATION' AND document_type_id IS NULL AND cardinality(candidate_document_types)=0
          AND ((disposition<>'KNOWN' AND cardinality(resolved_pages)=0)
            OR (disposition='KNOWN' AND cardinality(resolved_pages)>0 AND resolved_pages=original_pages)))
    ),
    CHECK (stage<>'CLASSIFICATION' OR disposition<>'AMBIGUOUS' OR cardinality(candidate_document_types)>=2)
);

CREATE INDEX document_stage_latest_idx
    ON document_stage_records(packet_document_id, stage, sequence DESC);

-- Immutability Enforcement
CREATE OR REPLACE FUNCTION reject_document_stage_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'document_stage_records is append-only';
END;
$$;
CREATE TRIGGER document_stage_records_no_mutation BEFORE UPDATE OR DELETE ON document_stage_records
FOR EACH ROW EXECUTE FUNCTION reject_document_stage_mutation();

-- 4. Packet Comparison Findings Table (Cross-Document Verification)
CREATE TABLE packet_comparison_findings (
    finding_id UUID PRIMARY KEY,
    packet_id UUID NOT NULL REFERENCES packets(packet_id),
    rule_id TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('CRITICAL','WARNING','INFO')),
    status TEXT NOT NULL CHECK (status IN ('OPEN','RESOLVED','DISMISSED')),
    target_documents UUID[] NOT NULL,
    discrepancy_details JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## 5. HTTP API Schemas

### Register Logical Document in Packet
`POST /v1/packets/{packet_id}/documents`

**Request Body Schema:**
```json
{
  "packet_document_id": "d1a2b3c4-58cc-4372-a567-0e02b2c3d111",
  "source_artifact": {
    "artifact_id": "art_packet_bundle_001",
    "sha256": "3a4b5c6d7e8f...",
    "byte_size": 1048576,
    "media_type": "application/pdf"
  },
  "original_pages": [1, 2],
  "provenance": {
    "client": "intake_daemon",
    "received_channel": "sftp"
  }
}
```

### Record Document Stage Result
`POST /v1/packets/{packet_id}/documents/{document_id}/stages`

**Request Body Schema (Classification):**
```json
{
  "stage_record_id": "s1a2b3c4-58cc-4372-a567-0e02b2c3d222",
  "stage": "CLASSIFICATION",
  "disposition": "KNOWN",
  "document_type_id": "bill_of_lading",
  "provenance": {
    "classifier": "layout_taxonomy_matcher_v1",
    "confidence": 0.98
  }
}
```

### Inspect Packet Status & Completeness
`GET /v1/packets/{packet_id}`

**Response (200 OK):**
```json
{
  "packet_id": "p1a2b3c4-58cc-4372-a567-0e02b2c3d000",
  "tenant_id": "tenant-corp-01",
  "packet_status": "PROCESSING",
  "completeness_state": "READY_FOR_VERIFICATION",
  "documents": [
    {
      "packet_document_id": "d1a2b3c4-58cc-4372-a567-0e02b2c3d111",
      "original_pages": [1, 2],
      "classification_disposition": "KNOWN",
      "document_type_id": "bill_of_lading",
      "segmentation_disposition": "KNOWN",
      "resolved_pages": [1, 2],
      "package_run_status": "COMPLETED",
      "acceptance_state": "AUTO_ACCEPTED",
      "rollup_status": "COMPLETED"
    }
  ]
}
```

---

## 6. Verification & Implementation References

- **Stage Record Service:** `src/idp_platform/packets/stages.py`
- **Rollup Engine:** `src/idp_platform/packets/rollup.py`
- **Cross-Document Verification:** `src/idp_platform/packets/verification.py`
- **Stage Records Unit Tests:** `tests/test_packet_stages.py`
- **Cross-Document Comparison Tests:** `tests/test_packet_comparison.py`
- **Acceptance Verification Command:**
  ```bash
  python -m unittest tests/test_packet_stages.py tests/test_packet_comparison.py
  python scripts/verify_build_complete.py --phase m3
  ```

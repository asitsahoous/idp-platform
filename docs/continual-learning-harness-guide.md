# Iron Mountain InSight DXP — IDP Agentic Harness
## Continual Learning, Golden Dataset Augmentation & Governed Promotion Guide

**Date:** November 12, 2026 (EST)  
**Repository:** [asitsahoous/idp-platform (`main`)](https://github.com/asitsahoous/idp-platform)  
**Word Document (`.docx`) in Repo:** [`docs/IDP_Continual_Learning_Harness_Guide.docx`](https://github.com/asitsahoous/idp-platform/blob/main/docs/IDP_Continual_Learning_Harness_Guide.docx)  
**Drive Strategy Root:** [IDP 2027 Strategy](https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel) → [03 · IDP Agentic Harness](https://drive.google.com/drive/folders/1YBsXBxaFTxHN10x2KOD0pUb15mj-T3UP) → [04 · GitHub idp-platform engineering sync](https://drive.google.com/drive/folders/1566YOAiY9PAtOXmLRclCAXAF_G2Qa7FP)

---

## 1. Executive Summary & Core Governance Invariants

The IDP Platform separates the **deterministic package execution runtime** from the **continual learning plane**:
- **Runtime ≠ Learning Plane:** During document processing, the LangGraph worker reads only immutable, SHA-256-pinned snapshots of platform element skills, type-by-element cells, and document-type packs (`domains/registry.py`). Capturing a reviewer correction or minting a label has **zero direct mutation path** to prompts, `SKILL.md` files, routing rules, or model weights.
- **Identity & Consent from Signed JWT Only:** Tenant ID, reviewer/approver identity (`sub`), training consent (`TENANT_TRAINING_ALLOWED` / `PLATFORM_ELEMENT_TRAINING_ALLOWED`), and `candidate_generation` permission derive strictly from validated OIDC JWT claims.
- **Unbroken Lineage Custody Chain:** Every promoted improvement must trace through:  
  `source package → execution run → learning evidence → GOLD/REVIEWED adjudication → immutable learning label → SHA-256 dataset snapshot → candidate draft → sealed held-out evaluation → independent admin approval → release pin`.
- **Golden Evaluation Fixtures Are Sacrosanct:** Static golden fixtures under `fixtures/` and `src/idp_platform/domains/.../v1/` are never edited to make a test pass. Dynamic learning data enters exclusively through append-only `learning_labels` and `dataset_snapshots`.

---

## 2. How Golden & Held-Out Datasets Are Augmented (`M1 → M4 → M5`)

1. **Static Repo Golden Baseline (`fixtures/`):** Serves as the immutable deterministic floor scored via `uv run idp fixture-score`. Never mutated by runtime or HITL.
2. **HITL Field Occurrence & Correction (`POST /v1/playground/occurrences/{occurrence_id}/review`):** When an operator reviews a document in Studio (`docs/m4-field-review.md`), only an explicit `CORRECT` decision with a confirmed controlled `reason_code` (`OCR_ERROR`, `MISSING_VALUE`, etc.) and bounded evidence region records a correction candidate. Original extraction values and evidence regions are never overwritten.
3. **Admin Quality Adjudication Gate (`POST /v1/field-decisions/{decision_id}/adjudications`):** Raw reviewer corrections are not automatically training material. A signed administrator records a quality tier: `GOLD`, `REVIEWED`, `WEAK`, `EXCLUDED`, or `CONFLICTED` (`src/idp_platform/storage/field_review_repository.py`).
4. **Minting Immutable Learning Labels (`POST /v1/field-adjudications/{adjudication_id}/labels`):** `DatasetRepository.create_label` (`src/idp_platform/storage/dataset_repository.py`) verifies that the decision is `action == 'CORRECT'` and `status in {'GOLD', 'REVIEWED'}`. Accepts, abstentions, escalations, and `WEAK`/`EXCLUDED`/`CONFLICTED` records are rejected. Valid records insert an append-only row into `learning_labels` preserving full lineage (`run_id`, `occurrence_id`, `adjudication_id`, `field_id`, `element_type`, `evidence_regions`).
5. **Augmenting Datasets via New Hash-Pinned Snapshots (`POST /v1/datasets`):** Datasets in `dataset_snapshots` (`docs/m4-label-datasets.md`) are **never mutated in place**. To augment a training or held-out dataset with newly adjudicated labels, an admin submits a new `DatasetSubmission` containing the expanded list of `label_ids`. The server sorts the UUIDs and computes `label_set_sha256 = SHA256(sorted(label_ids))`, creating a new immutable snapshot pin.
6. **Five Lineage-Grouped Evaluation Sets & Hard Disjointness Check:**
   - **Development / Training Set** (visible to candidate & pattern miners)
   - **Regression Bank** (guards previously fixed document layouts)
   - **Sealed Acceptance / Held-Out Set** (`suite_id` must start with `held-out:`)
   - **Blind Production Audit Set** (sampled production traffic for drift & safety monitoring)
   - **Challenge Sets** (adversarial / low-legibility stress cases)
   - **Hard SQL Disjointness Check:** In `ReleaseRepository.create()` (`src/idp_platform/storage/release_repository.py`), if `set(training_dataset.label_ids) & set(heldout_dataset.label_ids)` is non-empty, release creation is rejected with `409 ReleaseGateDenied("Held-out dataset overlaps the training dataset; it is not sealed")`.

---

## 3. Candidate Promotion, Shadow/Canary Routing, Rollback & Automatic Demotion (`M5.4 / M5.5`)

Implemented in [`src/idp_platform/api/promotion.py`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/api/promotion.py) and [`src/idp_platform/storage/release_repository.py`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/storage/release_repository.py):

### Lifecycle States
`DRAFT → EVALUATED | INCONCLUSIVE → APPROVED → SHADOW → CANARY → ACTIVE`  
Terminal states: `ROLLED_BACK`, `DEMOTED`

### Step-by-Step Promotion & Demotion Rules
1. **Candidate Draft Creation:**
   - From a `GOLD` learning evidence event (`POST /v1/learning-candidates`), or
   - From long-term pattern memory once a failure slice reaches `>= 3` occurrences (`POST /v1/playground/patterns/aggregate` → `POST /v1/playground/patterns/{snapshot_id}/proposals`).
   - Requires JWT training consent (`TENANT_TRAINING_ALLOWED` or `PLATFORM_ELEMENT_TRAINING_ALLOWED`) and `candidate_generation` permission.
2. **Release Snapshot (`DRAFT` — `POST /v1/releases`):** Pins `candidate_sha256`, `training_dataset_id`, `heldout_dataset_id`, and `runtime_config` (including `canary_percent`).
3. **Held-Out Evaluation Gate (`EVALUATED` vs. `INCONCLUSIVE` — `POST /v1/releases/{id}/evaluations`):**
   - Judged server-side; callers cannot assert `PASS`.
   - **Escape Veto:** Any `critical_escape` or `downstream_decision_correct == False` (overall or per document-type stratum) fails the gate.
   - **Minimum Stratum Sufficiency:** Every document type in the held-out set must have at least `IDP_HELDOUT_MIN_PER_TYPE` labels (default `3`); otherwise the result is `INCONCLUSIVE` and the incumbent stays active.
   - **Model Calibration Gate:** If `model_backed=True`, requires a verified `calibration_digest` (`POST /v1/calibrations` with ECE `<= 0.10`, sample count `>= 50`, freshness `<= 30 days`).
   - **Four-Score Scorecard (`docs/scorecard-proposal.md`):** (1) Extraction Quality (omission & fabrication separated), (2) Escape Safety (veto), (3) Calibration & Routing (ECE), (4) Economics (cost per accepted page). Never blended into a single combined score.
4. **Dual-Admin Approval (`APPROVED` — `POST /v1/releases/{id}/approval`):**
   - Requires `state == 'EVALUATED'`, `learning_frozen == False`, and **separation of duties** (`approver_id != created_by`).
   - Computes and locks `snapshot_sha256` across the release, candidate, training label set, held-out label set, runtime config, and passing evaluation.
5. **Shadow Mode (`SHADOW` — `POST /v1/releases/{id}/transitions`):**
   - Cannot skip `SHADOW` to jump directly to `CANARY` (`409 Conflict`).
   - `POST /v1/releases/{id}/route` records routing decisions append-only, but always returns `served=False, authority="NONE"`.
6. **Bounded Canary & Active Serving (`CANARY → ACTIVE`):**
   - Uses deterministic hashing `SHA256(f"{release_id}:{subject_key}") % 100 < canary_percent` (bounded to `1–25%`) with `authority="BOUNDED"`.
   - Re-verifies `snapshot_sha256` against the approval record on every single routing call.
7. **Automatic Tripwire Demotion (`DEMOTED` — `POST /v1/releases/{id}/tripwires` or auto-triggered on `/route`):**
   - Seven tripwire reason codes immediately and irreversibly transition any `APPROVED`, `SHADOW`, `CANARY`, or `ACTIVE` release to `DEMOTED` with `authority="NONE"`:
     1. `CUSTODY_FAILURE`
     2. `PROVENANCE_FAILURE`
     3. `INVALID_PIN` (e.g., if an out-of-band evaluation or dataset change alters `snapshot_sha256`, the next `/route` call auto-trips `INVALID_PIN` and demotes the release)
     4. `CRITICAL_ESCAPE`
     5. `IMMUTABLE_RULE_VIOLATION`
     6. `SAFETY_REGRESSION`
     7. `OPERATIONAL_DEGRADATION`
8. **Explicit Rollback & Tenant Learning Freeze:**
   - **Rollback:** `POST /v1/releases/{id}/transitions` with `to_state="ROLLED_BACK"` cleanly retires a release.
   - **Learning Freeze:** `POST /v1/learning-freeze` (`FREEZE` / `UNFREEZE`) halts all approvals, serving transitions, and canary authority across the tenant while baseline approved runtime pins continue serving.

---

## 4. Three-Layer Attribution & All Linked `SKILL.md` Files

### 4.1 Platform Element `SKILL.md` Files (`src/idp_platform/elements/*/v1/SKILL.md`)
- [`elements/checkbox_marks/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/checkbox_marks/v1/SKILL.md)
- [`elements/derived/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/derived/v1/SKILL.md)
- [`elements/free_text/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/free_text/v1/SKILL.md)
- [`elements/handwriting/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/handwriting/v1/SKILL.md)
- [`elements/key_value/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/key_value/v1/SKILL.md)
- [`elements/presence/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/presence/v1/SKILL.md)
- [`elements/table/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/table/v1/SKILL.md)
- [`elements/text/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/elements/text/v1/SKILL.md)

### 4.2 Trade Finance Document Type `SKILL.md` Files (`src/idp_platform/domains/trade_finance/*/v1/SKILL.md`)
- [`domains/trade_finance/bill_of_lading/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/domains/trade_finance/bill_of_lading/v1/SKILL.md)
- [`domains/trade_finance/certificate_of_origin/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/domains/trade_finance/certificate_of_origin/v1/SKILL.md)
- [`domains/trade_finance/commercial_invoice/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/domains/trade_finance/commercial_invoice/v1/SKILL.md)
- [`domains/trade_finance/documentary_credit/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/domains/trade_finance/documentary_credit/v1/SKILL.md)
- [`domains/trade_finance/insurance_document/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/domains/trade_finance/insurance_document/v1/SKILL.md)
- [`domains/trade_finance/packing_list/v1/SKILL.md`](https://github.com/asitsahoous/idp-platform/blob/main/src/idp_platform/domains/trade_finance/packing_list/v1/SKILL.md)

---

## 5. Architecture & Code Links

- [Continuous Learning & Agent Runtime (`docs/learning-loop.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/learning-loop.md)
- [M4 Field Review & Adjudication (`docs/m4-field-review.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/m4-field-review.md)
- [M4 Labels & Dataset Snapshots (`docs/m4-label-datasets.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/m4-label-datasets.md)
- [M4 Candidate Foundation (`docs/m4-candidate-foundation.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/m4-candidate-foundation.md)
- [M5 Playground, Promotion & Canary Plan (`docs/m5-playground-promotion-plan.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/m5-playground-promotion-plan.md)
- [M5 Operations, Audit Chain & Recovery (`docs/m5-operations.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/m5-operations.md)
- [Four-Score Evaluation Scorecard Proposal (`docs/scorecard-proposal.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/scorecard-proposal.md)
- [Document-Type Taxonomy & Onboarding (`docs/document-type-taxonomy.md`)](https://github.com/asitsahoous/idp-platform/blob/main/docs/document-type-taxonomy.md)
- [End-to-End Learning Loop Acceptance Test (`tests/acceptance/test_m5_learning_loop.py`)](https://github.com/asitsahoous/idp-platform/blob/main/tests/acceptance/test_m5_learning_loop.py)
- [Promotion & Tripwire Acceptance Test (`tests/acceptance/test_m5_promotion.py`)](https://github.com/asitsahoous/idp-platform/blob/main/tests/acceptance/test_m5_promotion.py)
- [Drive — 01 · Architecture Figures Folder](https://drive.google.com/drive/folders/1n1zcJGiUQyHRVpcf-WmS3hiBhGOBZmpn)
- [Drive — Epic 11 · Label Flywheel PRD Screens](https://drive.google.com/drive/folders/1FhIm5dhAZ1i81EsxbRAY1eCMoF1TYOJq)

# Complexity-Aware Model Routing

Status: Design / ADR (no runtime code changes in Phase A)

This document specifies how the IDP platform selects model profiles by task complexity to optimize cost across intake, parse/OCR, classification, document-type allocation, and element-level extraction, while preserving the platform's fail-closed trust and calibration model.

## 1. Problem and Non-Goals

### Problem

Running every extraction or parsing step at the highest-capability model tier wastes compute and model spend when a deterministic rule, text-only parser, or compact structured local model can satisfy the contract. Conversely, pinning every step to the cheapest tier increases verification failures and human review load on degraded scans, dense tables, or handwritten endorsements.

Complexity-aware routing is an **optimization, not a correctness requirement**. The platform already achieves correctness and safety through schema validation, evidence grounding (`_verify_evidence` in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py)), domain verification, and the calibration gate (`route_with_calibration` in [`src/idp_platform/evaluation/routing.py`](../src/idp_platform/evaluation/routing.py)). Tiered routing only pays off when three conditions hold simultaneously:

1. **Multiple tiers differ materially in cost** (for example, deterministic execution vs. local text/structured inference vs. vision inference vs. heavy OCR).
2. **A cheaper tier suffices for a meaningful fraction of work** (clean digital text blocks, regex-extractable identifiers, derived arithmetic fields, or unambiguous classification markers).
3. **Insufficiency is cheaply detectable** via deterministic checks (missing evidence quote, bounding-box mismatch, schema violation, thin classifier margin, or sub-threshold confidence) before output is accepted.

### Where Routing Must Live vs. Where It Is Prior/Budget Only

Routing is **layered, not one switch**:

- **Must live (primary precision and cost levers):**
  - **Element-level selection and escalation:** Choosing the cheapest allowed profile per field and escalating one tier on low confidence or verification failure while budget remains.
  - **Parse / OCR tier selection:** Choosing between native text extraction, standard OCR, and heavy vision/VLM OCR. In the real Coforge Trade Finance corpus (~762 PDFs, modeled by [`samples/trade_finance/`](../samples/trade_finance/) and documented in [`docs/trade-finance-sample-stack.md`](trade-finance-sample-stack.md)), the PDFs are scanned images with no text layer, making OCR-tier routing a primary real-world cost lever.
- **High-value if LLM-backed:**
  - **Classification and page splitting:** Deterministic marker rules run first; an LLM tier is invoked only when marker evidence has a thin margin or returns `AMBIGUOUS` / `UNKNOWN`.
- **Prior and budget allocation only (never executes models directly):**
  - **Intake:** Captures coarse priors (byte size, page count, media type, optional declared type hint).
  - **Document-type harness:** Acts as an **allocator, not an executor**. It combines the document-type prior with parse/scan-quality signals to set the starting tier and per-document cost budget for element executors.

### Non-Goals

- Relaxing fail-closed safety, evidence grounding, or schema validation for cheaper tiers.
- Allowing cost optimization or routing heuristics to grant acceptance authority.
- Inventing or defaulting unit costs; cost accounting in [`src/idp_platform/evaluation/cost.py`](../src/idp_platform/evaluation/cost.py) requires explicit measured inputs.
- Modifying runtime code, migrations, or element manifests in this design phase.

### Current State in the Codebase

No complexity-aware model selector exists today. The codebase contains deliberate seams prepared for it:

- **Trust gate only:** `route_with_calibration` in [`src/idp_platform/evaluation/routing.py`](../src/idp_platform/evaluation/routing.py) evaluates provider, model reference, confidence, and a SHA-256-verified calibration report to return `"fixture"`, `"CALIBRATED_OLLAMA"`, or `"REVIEW_REQUIRED"`.
- **Per-element capability allow-list:** `allowed_model_profiles` in each `src/idp_platform/elements/<kind>/v1/element_manifest.json` constrains which profiles an element kind may ever use:
  - `Derived` ([`src/idp_platform/elements/derived/v1/element_manifest.json`](../src/idp_platform/elements/derived/v1/element_manifest.json)): `["deterministic-only"]`
  - `Text`, `KeyValue`, `FreeText` ([`src/idp_platform/elements/text/v1/element_manifest.json`](../src/idp_platform/elements/text/v1/element_manifest.json), [`src/idp_platform/elements/key_value/v1/element_manifest.json`](../src/idp_platform/elements/key_value/v1/element_manifest.json), [`src/idp_platform/elements/free_text/v1/element_manifest.json`](../src/idp_platform/elements/free_text/v1/element_manifest.json)): `["fixture-v1", "local-ollama-structured-v1"]`
  - `Table`, `CheckboxMarks`, `Handwriting`, `Presence` ([`src/idp_platform/elements/table/v1/element_manifest.json`](../src/idp_platform/elements/table/v1/element_manifest.json), [`src/idp_platform/elements/checkbox_marks/v1/element_manifest.json`](../src/idp_platform/elements/checkbox_marks/v1/element_manifest.json), [`src/idp_platform/elements/handwriting/v1/element_manifest.json`](../src/idp_platform/elements/handwriting/v1/element_manifest.json), [`src/idp_platform/elements/presence/v1/element_manifest.json`](../src/idp_platform/elements/presence/v1/element_manifest.json)): `["fixture-v1", "local-ollama-vision-v1"]`
- **Binding and gateway fields:** `DomainBinding.model_registry_version` in [`src/idp_platform/domains/registry.py`](../src/idp_platform/domains/registry.py) pins `"fixture-v1"` across registered packs, and `ModelRequest.model_profile` in [`src/idp_platform/providers/model_gateway.py`](../src/idp_platform/providers/model_gateway.py) carries the selected profile identifier into `ModelGateway.invoke`.
- **Unused confidence contract fields:** Element manifests declare required confidence outputs (`structure_confidence` in `Table`, `calibrated_confidence` in `CheckboxMarks`, `per_line_confidence` in `Handwriting`), and parse artifacts validate per-line handwriting confidence and mark confidence in `_validate_document` ([`src/idp_platform/providers/parser_gateway.py`](../src/idp_platform/providers/parser_gateway.py)), plus provisional thresholds in [`src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_policy.provisional.json`](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_policy.provisional.json), but no runtime selector consumes them yet to choose or escalate models.
- **Post-hoc cost measurement:** `fully_loaded_cost_per_accepted_page` in [`src/idp_platform/evaluation/cost.py`](../src/idp_platform/evaluation/cost.py) computes cost after runs complete rather than enforcing an in-flight budget.
- **Same-tier retries:** `build_package_graph` in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py) retries eligible fields up to `RetryPolicy` limits (`default_max_attempts`, `field_max_attempts`), calling `domain_harness.retry` at the same tier without escalating `model_profile`.

---

## 2. Principles and the Three Governing Forces

Routing is governed by three distinct forces that must never be conflated:

1. **Policy flows down (budget and allow-lists):** Tenant and document-type policy establish the maximum allowed tier, whether non-loopback providers are permitted, the per-document cost ceiling, and the retry attempt cap (`RetryPolicy` in [`src/idp_platform/contracts/domain.py`](../src/idp_platform/contracts/domain.py)). Each element's `allowed_model_profiles` sets a hard capability boundary.
2. **Evidence flows up (escalation):** Scan-quality degradation, thin classification margins (`MIN_EVIDENCE` and runner-up margin in `classify()` within [`src/idp_platform/runtime/packet_stages.py`](../src/idp_platform/runtime/packet_stages.py)), low element confidence (`structure_confidence`, `per_line_confidence`, `calibrated_confidence`), and verification errors from `_verify_evidence` ([`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py)) or `DomainHarness.verify` push a unit one tier up the ladder, strictly bounded by remaining budget and the element's `allowed_model_profiles`.
3. **Trust gate is orthogonal and terminal for authority:** `route_with_calibration` in [`src/idp_platform/evaluation/routing.py`](../src/idp_platform/evaluation/routing.py) is the sole gate that determines whether a model output carries `CALIBRATED_OLLAMA` authority or routes to `REVIEW_REQUIRED`. Selecting a cheaper or more expensive tier never bypasses calibration verification. Cost optimization must never grant authority.

Additional invariants:

- **Deterministic-first:** Whenever a field is `Derived` or satisfied by a deterministic rule/fixture, Tier 0 executes without invoking a language or vision model.
- **Cost is measured, never invented:** In-flight budget tracking consumes actual token/page counters (`ModelResponse.usage` in [`src/idp_platform/providers/model_gateway.py`](../src/idp_platform/providers/model_gateway.py)) multiplied by configured rate tables; if rate inputs are absent, cost reporting remains `INCOMPLETE` as enforced by [`src/idp_platform/evaluation/cost.py`](../src/idp_platform/evaluation/cost.py).
- **Append-only replayability:** Every routing decision is persisted immutably with its inputs, chosen profile, and escalation reason, following the append-only pattern of `routing_decisions` in [`src/idp_platform/storage/migrations/017_routing_decisions.sql`](../src/idp_platform/storage/migrations/017_routing_decisions.sql).

---

## 3. Complexity Signals (Inputs)

Signals are gathered progressively as a document moves through the pipeline:

### 3.1 Intake and Document-Type Priors

- **Intake prior:** Byte length, sniffed media type (`sniff_media_type` in [`src/idp_platform/providers/parser_gateway.py`](../src/idp_platform/providers/parser_gateway.py)), page count (once inspected), and any declared document-type hint. PDFs without a text layer or raw raster images (`image/png`, `image/jpeg`, `image/tiff`) immediately signal that OCR is required.
- **Document-type prior (`routing_profile`):** A static, versioned configuration pinned alongside each `(sector_id, document_type_id, version)` snapshot in [`src/idp_platform/domains/registry.py`](../src/idp_platform/domains/registry.py). It specifies:
  - `baseline_tier`: Default starting tier for elements of this document type.
  - `max_document_budget_units`: Relative compute/token budget allocated to a single document of this type.
  - `field_consequence_class`: Mapping of `field_id` to `high`, `medium`, or `low` consequence thresholds (aligning with [`src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_policy.provisional.json`](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_policy.provisional.json)).

### 3.2 Parse and Per-Document Scan Signals

Produced at the parser boundary (`ParserGateway.parse` / `DoclingSandboxParser` in [`src/idp_platform/providers/parser_gateway.py`](../src/idp_platform/providers/parser_gateway.py)):

- `has_native_text_layer`: Boolean indicating whether pages contain extractable character streams vs. raster scans only (crucial for the scanned PDFs in the Coforge Trade Finance stack).
- `page_count` and `element_density`: Total pages and elements per page from `pages[]` and `elements[]`.
- `observed_element_kinds`: Presence of complex visual elements (`table`, `handwriting_region`, `mark_region`, `signature_region`, `stamp_region`), already summarized for onboarding by `observed_element_kinds()` in [`src/idp_platform/runtime/packet_stages.py`](../src/idp_platform/runtime/packet_stages.py).
- `scan_quality_score`: Aggregated page-level legibility metric in `[0.0, 1.0]` derived from OCR token/line confidences (such as `handwriting_region.lines[].confidence` and `mark_region.confidence` validated in `_validate_document`), page rotation (`0`, `90`, `180`, `270`), and image resolution (`width`, `height`).

### 3.3 Classification Signals

Produced by `classify()` and `split_pages()` in [`src/idp_platform/runtime/packet_stages.py`](../src/idp_platform/runtime/packet_stages.py):

- `top_score` vs. `MIN_EVIDENCE` (currently `2`).
- `margin`: Difference between `ranked[0][1]` and `ranked[1][1]`.
- `disposition`: `StageDisposition.KNOWN`, `StageDisposition.AMBIGUOUS` (`reason_code="competing_type_evidence"`), or `StageDisposition.UNKNOWN` (`reason_code="insufficient_type_evidence"`).

### 3.4 Element-Level Signals

Produced before and during element execution:

- **Static field contract (`ElementFieldContract` in [`src/idp_platform/contracts/domain.py`](../src/idp_platform/contracts/domain.py)):** `kind` (`ElementKind`), `evidence_required`, `retry_eligible`, `regex`, and `boolean_mapping`.
- **Element skill manifest:** `allowed_model_profiles` and `output_contract` in `src/idp_platform/elements/<kind>/v1/element_manifest.json`.
- **Runtime confidence and verification signals:**
  - `structure_confidence` (required by `Table` output contract).
  - `per_line_confidence` (required by `Handwriting` output contract, plus minimum bound in `cells/handwriting.json` validated by `_validate_element_executor_config` in [`src/idp_platform/domains/registry.py`](../src/idp_platform/domains/registry.py)).
  - `calibrated_confidence` (required by `CheckboxMarks` output contract).
  - Verification errors returned by `_verify_evidence` in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py) and `DomainHarness.verify`.

---

## 4. Model Ladder and Cost Tiers

The model ladder is ordered from lowest to highest cost. Every stage selects the lowest tier permitted by the unit's allow-list and the current complexity signals.

| Tier | Tier Name | Mapped `allowed_model_profiles` / Providers | Primary Stage Usage | Relative Cost Units | Authority Requirement |
|---|---|---|---|---|---|
| Tier 0 | Deterministic / Rule / Native Text | `deterministic-only`, `fixture-v1`, `local-marker-rules`, native PDF text | `Derived` fields, regex `Text` fields, `Presence` boolean mappings, marker `classify()`, saved parse fixtures | `0` (baseline CPU only) | Deterministic contract / fixture baseline |
| Tier 1 | Compact Local Structured / Fast OCR | `local-ollama-structured-v1`, `DoclingSandboxParser` (standard OCR) | `Text`, `KeyValue`, `FreeText` extraction; thin-margin text classification escalation; clean scan OCR | `1x` | Requires verified calibration report (`CALIBRATED_OLLAMA`) or routes to `REVIEW_REQUIRED` |
| Tier 2 | Local Vision / Heavy Layout OCR | `local-ollama-vision-v1`, `DoclingSandboxParser` (high-DPI vision/table OCR) | `Table`, `CheckboxMarks`, `Handwriting`, `Presence` crop analysis; degraded or skewed scan OCR | `4x - 10x` | Requires verified calibration report (`CALIBRATED_OLLAMA`) or routes to `REVIEW_REQUIRED` |
| Tier 3 | Policy-Gated Hosted Model (Optional) | Explicit future hosted profile (disabled by default; loopback-only today) | Opt-in escalation for unresolved high-consequence fields when tenant policy permits external transfer | `20x+` | Explicit tenant data-egress policy + verified calibration report; otherwise forbidden |
| Terminal | Human Review Queue | `REVIEW_REQUIRED` (`AcceptanceState.PENDING_REVIEW`) | Budget exhausted, attempt cap reached, uncalibrated model profile, or persistent verification failure | Reviewer labor (`review_minutes * reviewer_hourly_rate`) | Human review decision (`ACCEPT_EXCEPTIONS` or `REJECT_PACKAGE`) |

Notes on tier boundaries:

- `OllamaModelGateway` in [`src/idp_platform/providers/model_gateway.py`](../src/idp_platform/providers/model_gateway.py) enforces loopback-only URLs (`localhost`, `127.0.0.1`, `::1`). Tier 3 is a design placeholder and cannot be selected without a separate adapter and explicit tenant policy.
- An element with `allowed_model_profiles: ["deterministic-only"]` (such as `Derived`) is pinned to Tier 0; the router can never escalate it to Tier 1 or Tier 2.

---

## 5. Layered Decision Points and Pure Routing Contract

### 5.1 Pure Per-Stage Routing Contract

Every stage that can choose among execution tiers implements the same pure function shape:

```python
def route(
    unit: RoutingUnit,
    signals: ComplexitySignals,
    type_prior: RoutingProfile,
    remaining_budget: BudgetState,
) -> RouteSelection:
    ...
```

Where:

- `unit`: Identifies the stage and target (`stage="PARSE" | "CLASSIFY" | "ELEMENT"`, `document_id`, optional `field_id`, `element_kind`, `attempt_number`, and `allowed_model_profiles`).
- `signals`: Immutable snapshot of stage-relevant metrics (`scan_quality_score`, `has_native_text_layer`, `classifier_margin`, prior attempt `confidence`, `evidence_errors`).
- `type_prior`: The pinned `RoutingProfile` from the domain pack (or sector default prior to classification).
- `remaining_budget`: Remaining cost units for the document and remaining attempts for the field from `RetryPolicy`.
- `RouteSelection`: Returns `model_profile` (guaranteed to be a member of `unit.allowed_model_profiles`, or `"REVIEW_REQUIRED"` when no valid profile fits within `remaining_budget`), `tier`, `estimated_cost_units`, and `reason_code`.

Because `route(...)` is a pure function of its arguments, replaying a checkpointed graph node with identical state and pinned snapshots yields the exact same `RouteSelection`.

### 5.2 The Five Layered Decision Points

1. **(a) Intake (Coarse Prior Only):**
   - Inspects byte size, media type (`sniff_media_type`), and optional caller-supplied document-type hint.
   - Does **not** select an extraction model. It attaches an initial envelope budget and flags whether binary parsing (`DoclingSandboxParser`) is needed versus canonical JSON (`SavedParseArtifactParser`).
2. **(b) Parse / OCR (`src/idp_platform/providers/parser_gateway.py`):**
   - `ParserGateway.parse` is the parser boundary.
   - For PDFs with an embedded text layer and clean geometry, a fast text/layout pass suffices.
   - For scanned image PDFs (the standard in the Coforge Trade Finance corpus; see [`samples/trade_finance/`](../samples/trade_finance/) and [`docs/trade-finance-sample-stack.md`](trade-finance-sample-stack.md)) or raster images, the parser selects the OCR tier and emits per-page scan-quality signals (`scan_quality_score`, character/line confidence summaries, rotation) into the parse artifact metadata.
3. **(c) Classification and Page Splitting (`src/idp_platform/runtime/packet_stages.py`):**
   - `classify()` and `split_pages()` run Tier 0 deterministic marker rules (`CLASSIFIER_VERSION = "marker-rules/2"`, `MIN_EVIDENCE = 2`) first at near-zero cost.
   - If `classify()` returns `StageDisposition.KNOWN` with a clear margin (`top >= MIN_EVIDENCE` and `top > runner_up`), classification completes at Tier 0.
   - Escalation to a Tier 1 structured classifier model occurs **only** when marker evidence yields `StageDisposition.AMBIGUOUS` (`competing_type_evidence`) or `StageDisposition.UNKNOWN` (`insufficient_type_evidence`) and tenant policy enables model-assisted classification. Unregistered types still fail closed via `extraction_registered()`.
4. **(d) Document-Type Harness as Allocator (`src/idp_platform/providers/domain_harness.py`, `src/idp_platform/contracts/domain.py`):**
   - Once the document type is bound via `resolve_domain_binding` and `create_domain_harness(binding)`, the `DomainHarness` acts as an **allocator, not an executor**.
   - It reads the type's pinned `routing_profile` and combines it with the parse artifact's scan signals (`scan_quality_score`, `observed_element_kinds`, `page_count`) to initialize the document's `starting_tier` and `remaining_budget`.
5. **(e) Element-Level Selector and Escalator (`src/idp_platform/elements/<kind>/v1/element_manifest.json`, `src/idp_platform/runtime/pipeline.py`):**
   - This is the **primary precision point**. For each field in `ElementContract.fields`:
     - **Initial selection (`attempt == 1`):** Intersects the document's `starting_tier` with the element skill's `allowed_model_profiles`. If the field has a deterministic rule (for example, `Derived`, or `Text` with a `regex` in `ElementFieldContract`) and `"fixture-v1"` / `"deterministic-only"` is allowed, it starts at Tier 0; otherwise it selects the lowest allowed profile at or above `starting_tier`.
     - **Verification and confidence check:** After execution, `_validate_values`, `_verify_evidence` (in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py)), and `DomainHarness.verify` check grounding, quotes, bounding boxes, and element confidence (`structure_confidence`, `per_line_confidence`, `calibrated_confidence`) against the field's consequence threshold.
     - **Escalation (`attempt > 1`):** If verification fails or confidence falls below threshold, and the field is `retry_eligible` with attempts remaining in `RetryPolicy` and cost remaining in `remaining_budget`, `route(...)` escalates **one tier** within `allowed_model_profiles` (for example, from deterministic/regex or Tier 1 structured up to Tier 2 vision where allowed).
     - **Exhaustion:** If no higher profile exists in `allowed_model_profiles`, or `RetryPolicy` / `remaining_budget` is exhausted, the field is added to `exception_fields` and routes to `REVIEW_REQUIRED` (`AcceptanceState.PENDING_REVIEW`).
     - **Terminal Trust Gate:** Before any model-produced field can contribute to `AcceptanceState.AUTO_ACCEPTED`, `route_with_calibration` ([`src/idp_platform/evaluation/routing.py`](../src/idp_platform/evaluation/routing.py)) verifies the active calibration report for that exact `model_profile` and underlying model reference.

### 5.3 Layered Routing Flowchart

```mermaid
flowchart TD
  intake["(a) Intake: coarse prior (bytes, pages, media type, type hint)"] --> parseGate["(b) Parse / OCR gateway: select parser tier, emit scan_quality_score"]
  parseGate --> classifyTier0["(c) Classify / split Tier 0: marker rules (MIN_EVIDENCE, margin)"]
  classifyTier0 --> classMargin{"Margin clear (KNOWN)?"}
  classMargin -->|yes| allocator["(d) Doc-type harness allocator: set starting_tier + doc budget"]
  classMargin -->|"no (AMBIGUOUS / UNKNOWN)"| classifyEscalate["Optional Tier 1 classifier escalation or onboarding proposal"]
  classifyEscalate --> allocator
  allocator --> elemSelect["(e) Element selector: intersect tier with allowed_model_profiles"]
  elemSelect --> runUnit["Execute element at chosen model_profile"]
  runUnit --> verifyStep{"_verify_evidence, domain verify, and confidence ok?"}
  verifyStep -->|yes| trustGate["Terminal trust gate: route_with_calibration"]
  verifyStep -->|"no, retry_eligible and budget remains"| escalate["Escalate one tier within allowed_model_profiles"]
  escalate --> elemSelect
  verifyStep -->|"no, cap or allow-list exhausted"| review["REVIEW_REQUIRED (PENDING_REVIEW)"]
  trustGate -->|CALIBRATED_OLLAMA or fixture| accept["Accept field with bounded authority"]
  trustGate -->|REVIEW_REQUIRED| review
```

---

## 6. Cost Accounting and Guardrails

### 6.1 Budget Envelope and Ceiling Enforcement

- **Per-document budget ceiling (`max_document_budget_units`):** Initialized by the document-type allocator from `routing_profile.json`. Each model invocation deducts cost units computed from `ModelResponse.usage` (`prompt_eval_count`, `eval_count` in [`src/idp_platform/providers/model_gateway.py`](../src/idp_platform/providers/model_gateway.py)) or parser page counters.
- **Per-field attempt ceiling (`RetryPolicy`):** Bound by `default_max_attempts` and `field_max_attempts` in `retry_policy.json` (enforced by `_next_retry_field` and `package_recursion_limit` in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py)).
- **Fail-safe fallback to review:** Hitting either the per-document cost ceiling or the per-field attempt ceiling halts further escalation immediately and marks the unresolved fields as exceptions (`AcceptanceState.PENDING_REVIEW`). A budget cap never causes an unverified value to be accepted.

### 6.2 Integration with `cost.py`

In-flight budget units guard runtime spend, while financial reporting remains anchored in `fully_loaded_cost_per_accepted_page` ([`src/idp_platform/evaluation/cost.py`](../src/idp_platform/evaluation/cost.py)):

- Every attempt record emitted in `PipelineState.attempts` records `model_profile`, `provider_reference`, and `usage` token/page counts.
- Aggregated run usage feeds `model_cost` and `compute_cost` inputs to `fully_loaded_cost_per_accepted_page`.
- Reviewer time spent on `REVIEW_REQUIRED` escalations feeds `review_minutes`. Because routing is an optimization over total cost per accepted page, a routing policy that saves `model_cost` by pushing excessive pages into human review will surface immediately as a regression in `fully_loaded_cost_per_accepted_page`.

---

## 7. Auditability and Decision Ledger

Every invocation of `route(...)` across parse, classify, and element execution must produce an immutable, replayable decision record.

Following the append-only database pattern established in [`src/idp_platform/storage/migrations/017_routing_decisions.sql`](../src/idp_platform/storage/migrations/017_routing_decisions.sql) (which enforces immutability via `BEFORE UPDATE OR DELETE ... EXECUTE FUNCTION reject_field_review_mutation()`), task-level complexity routing records capture:

- `run_id`, `tenant_id`, and `stage` (`PARSE`, `CLASSIFICATION`, `ELEMENT_EXTRACT`, `ELEMENT_RETRY`).
- `field_id`, `element_kind`, and `attempt` (for element stages).
- `allowed_model_profiles`: The exact tuple resolved from the pinned `ElementSkillSnapshotRef` (`resolve_element_skill_snapshot` in [`src/idp_platform/domains/registry.py`](../src/idp_platform/domains/registry.py)).
- `signals_snapshot`: JSON object recording the exact `scan_quality_score`, `classifier_margin`, prior `confidence`, and `evidence_errors` that drove the choice.
- `chosen_tier` and `chosen_model_profile`: The output of `route(...)`.
- `remaining_budget_before` and `cost_units_consumed`.
- `calibration_route`: The terminal outcome returned by `route_with_calibration` (`fixture`, `CALIBRATED_OLLAMA`, or `REVIEW_REQUIRED`) and `calibration_digest`.
- `reason_code`: Deterministic code explaining the selection or escalation (for example, `baseline_tier_selected`, `escalated_low_confidence`, `escalated_verify_failure`, `budget_ceiling_reached`, `uncalibrated_profile_review`).

In addition to database persistence, per-field attempt records inside `PipelineState.attempts` and the terminal `manifest` node in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py) include the routing decision summary so artifact manifests remain self-contained for offline audit verification.

---

## 8. Seam Mapping to Existing Codebase

Every component in this design maps onto an existing file, contract, or symbol verified in the repository:

| Design Concept | Existing File Path | Existing Symbol / Field | Planned Extension (Later Phases) |
|---|---|---|---|
| Parser / OCR boundary and scan signals | [`src/idp_platform/providers/parser_gateway.py`](../src/idp_platform/providers/parser_gateway.py) | `ParserGateway.parse`, `DoclingSandboxParser`, `_validate_document` | Emit optional `scan_signals` (`has_native_text_layer`, `scan_quality_score`) on canonical parse artifacts; allow parser tier selection for scanned PDFs |
| Classification Tier 0 and margin signal | [`src/idp_platform/runtime/packet_stages.py`](../src/idp_platform/runtime/packet_stages.py) | `classify`, `split_pages`, `MIN_EVIDENCE`, `Classification`, `observed_element_kinds` | Expose classifier margin in `Classification`; add optional Tier 1 model classifier fallback when disposition is `AMBIGUOUS` or `UNKNOWN` |
| Document-type binding and routing prior | [`src/idp_platform/domains/registry.py`](../src/idp_platform/domains/registry.py) | `DomainBinding`, `model_registry_version`, `resolve_element_skill_snapshot`, `resolve_retry_policy` | Add `routing_profile_filename` to `DomainBinding` (alongside `retry_policy_filename`) and a `resolve_routing_profile(binding)` loader covered by `resolve_type_snapshot` digest |
| Provisional confidence policy per type | [`src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_policy.provisional.json`](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_policy.provisional.json) | `thresholds` (`high`, `medium`, `low`), `always_exception` | Promote into versioned `routing_profile.json` per domain pack with `baseline_tier`, `max_document_budget_units`, and per-field consequence classes |
| Doc-type harness as allocator | [`src/idp_platform/providers/domain_harness.py`](../src/idp_platform/providers/domain_harness.py), [`src/idp_platform/contracts/domain.py`](../src/idp_platform/contracts/domain.py) | `create_domain_harness`, `DomainHarness`, `ElementContract`, `ElementFieldContract`, `RetryPolicy` | Supply document-level allocation (`starting_tier`, `remaining_budget`) from `DomainBinding` + parse scan signals into element executors |
| Per-element capability allow-list | `src/idp_platform/elements/<kind>/v1/element_manifest.json` (8 manifests: `text`, `table`, `presence`, `key_value`, `handwriting`, `free_text`, `derived`, `checkbox_marks`) | `allowed_model_profiles`, `output_contract` (`structure_confidence`, `per_line_confidence`, `calibrated_confidence`) | Intersect requested tier with `allowed_model_profiles` in `route(...)`; validate produced confidence fields against `routing_profile` thresholds |
| Model invocation profile | [`src/idp_platform/providers/model_gateway.py`](../src/idp_platform/providers/model_gateway.py) | `ModelRequest.model_profile`, `ModelResponse.usage`, `ModelGateway.invoke`, `OllamaModelGateway` | Map `model_profile` (e.g., `local-ollama-structured-v1` vs. `local-ollama-vision-v1`) to concrete pinned model tags via `model_registry_version` |
| Graph verification and retry loop | [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py) | `PipelineState`, `_verify_evidence`, `_next_retry_field`, `build_package_graph` (`extract`, `verify`, `retry`, `rollup`, `manifest`) | Pass attempt number, verification errors, and remaining budget into `route(...)` on `retry` so eligible retries escalate one tier within `allowed_model_profiles` |
| Terminal calibration and trust gate | [`src/idp_platform/evaluation/routing.py`](../src/idp_platform/evaluation/routing.py) | `route_with_calibration` | Keep terminal and unchanged in authority semantics; evaluate per-element chosen `model` and `calibration_report` before permitting auto-acceptance |
| Cost accounting | [`src/idp_platform/evaluation/cost.py`](../src/idp_platform/evaluation/cost.py) | `fully_loaded_cost_per_accepted_page` | Feed aggregated per-tier `ModelResponse.usage` and parser tier counters into `model_cost` and `compute_cost` inputs |
| Append-only routing ledger | [`src/idp_platform/storage/migrations/017_routing_decisions.sql`](../src/idp_platform/storage/migrations/017_routing_decisions.sql) | `routing_decisions`, `reject_field_review_mutation` | Add a companion append-only table (or stage-decision ledger) protected by `reject_field_review_mutation()` for per-unit complexity routing decisions |
| Trade Finance sample corpus | [`samples/trade_finance/README.md`](../samples/trade_finance/README.md), [`docs/trade-finance-sample-stack.md`](trade-finance-sample-stack.md) | `samples/trade_finance/manifest.json` (40 committed JSON samples; ~762 scanned PDFs in external Coforge stack) | Benchmark OCR-tier selection on the external scanned PDF stack and element-tier escalation on committed and generated sample packs |

---

## 9. Phased Implementation Plan

1. **Phase A — Design and ADR (Current):**
   - Land this specification in `docs/model-routing-complexity.md` and record the architectural decision in `BUILD_LOG.md`. Zero runtime, schema, or manifest changes.
2. **Phase B — Declarative `routing_profile` and Pure Selector (Defaulting to Tier 0):**
   - Define `RoutingProfile`, `ComplexitySignals`, `BudgetState`, and the pure `route(unit, signals, type_prior, remaining_budget) -> RouteSelection` function in `src/idp_platform/evaluation/routing.py` (alongside `route_with_calibration`).
   - Add versioned `routing_profile.json` files to registered domain packs, defaulting to `"fixture-v1"` / Tier 0 so all existing deterministic tests and digests remain reproducible.
3. **Phase C — Wire Allocator and Element Selector Behind the Trust Gate:**
   - Update the domain harness allocator and `build_package_graph` (`extract` and `retry` nodes in [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py)) to invoke `route(...)`, record routing decisions in `PipelineState.attempts` and an append-only ledger table, and pass the selected `model_profile` into `ModelRequest`.
   - Enforce `route_with_calibration` on every model-backed attempt output.
4. **Phase D — Per-Tier Calibration and OCR / Element Escalation on Scanned Corpus:**
   - Produce sealed calibration reports per `(model_profile, model_reference)` tier.
   - Enable Tier 1 -> Tier 2 escalation on low confidence or `_verify_evidence` failure, and benchmark `fully_loaded_cost_per_accepted_page` against both `samples/trade_finance/` and the scanned Coforge Trade Finance PDF stack.

---

## 10. Open Questions

1. **Concrete local model pairings per profile:** Which exact local Ollama model tags should back `local-ollama-structured-v1` (Tier 1) versus `local-ollama-vision-v1` (Tier 2) on 16 GB developer machines vs. GPU server hosts while keeping `qwen3.5:4b-mlx` as the baseline local model?
2. **Scan-quality scoring formula in `DoclingSandboxParser`:** Should `scan_quality_score` be computed inside `idp_platform.providers.docling_sandbox_worker` from page DPI + OCR token confidence quartiles, or by a lightweight pre-parse image inspection step on the rendered `pypdfium2` bitmap before Docling runs?
3. **Classifier escalation boundary:** When `classify()` in [`src/idp_platform/runtime/packet_stages.py`](../src/idp_platform/runtime/packet_stages.py) returns `AMBIGUOUS` or `UNKNOWN`, should Tier 1 model classification run over the first page's extracted text only, or should unresolved classification always go straight to human review / `propose_document_type()` in local-only deployments?
4. **Ledger granularity:** Should per-element complexity routing records live in a new dedicated append-only SQL table (migration `019_*`) or be persisted as structured payloads on existing execution event / attempt records?

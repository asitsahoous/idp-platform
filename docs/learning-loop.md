# Continuous Learning and Agent Runtime

This design follows the supplied Harness Architecture §§7–9 and Implementation Blueprint §14. It keeps learning outside the deterministic package runtime. The runtime only reads approved, pinned artifacts; the learning plane creates candidates and can move a pin only through a governed release.

## Agent runtime

The platform uses LangGraph as a durable, explicit workflow runtime. Each node has a named responsibility, inputs, outputs, and bounded retry behavior. PostgreSQL checkpoints graph state; the separate business tables, append-only execution events, transactional outbox, execution leases, and immutable artifact store remain authoritative for package lifecycle and audit history.

Models are called only through `ModelGateway`. A model can propose schema-bound values, but deterministic schema validation, evidence checks, and domain rules decide whether the result can advance. The graph does not let a model edit domain contracts, policies, or its own workflow. Human review will be a defined graph state/interrupt in the review milestone, not an autonomous agent escalation.

The current M1 path is deterministic and does not call an LLM. Ollama with the already-installed Qwen3.5 4B MLX model is the selected local option for later comparisons; the fixture path remains the default until evaluation can compare it. No hosted model is configured.

## Learning loop

The complete learning plane is intentionally phased. Correction evidence starts in M1; its consumers arrive later. This prevents early corrections from being recorded in an incomplete format and later being impossible to use safely.

### M1 capture: implemented

`POST /v1/packages/{run_id}/learning-evidence` stores an immutable correction, adjudication, or blind-audit event with idempotency protection. Its fixed record includes:

- package/run and document identifiers, field/element/type context, layout and source family;
- original and corrected values, marked as source truth, business-normalized value, or reviewer disposition;
- source page, evidence regions, optional crop reference, reason code, and the exception that triggered review or `blind_audit`;
- reviewer, time, adjudication status, tenant consent state, permission scope, and provenance.

Creating this event also adds a `LEARNING_EVIDENCE_CAPTURED` entry to the package's append-only execution history. Capture alone has no path to prompts, rules, routing, retrieval, calibration, candidate generation, or model training.

The element-harness registry supplies the later candidate service with a
pinned platform element skill and a pinned type-by-element cell for every
declared field. A correction can therefore be attributed against the exact
three layers it used: element, cell, and document type.

### Ownership and lineage

One evidence event can later support separate candidates at three levels, with no automatic fan-out:

| Level | Can learn | Must not learn |
|---|---|---|
| Platform element | generic table, OCR, geometry, and presence mechanics | type semantics or business rules |
| Type × element cell | scoped behavior for an element in one document type | generic mechanics or a copied type skill |
| Document type | schema, field meaning, normalization, abstention and validation | lessons from other types |

Any deployed learning change must be traceable through: source package → execution → evidence event → adjudicated label → dataset version → candidate → evaluation → approval → deployed artifact → subsequent outcomes. A missing link blocks promotion.

### New document types

The three levels above assume the document type is already known. A separate pathway
handles types the platform has **never modeled**. Classification markers are built from the
canonical taxonomy registry (`domains/document_types.py`), so every recognized type routes
correctly even without an extraction pack. When a document matches no profile,
`propose_document_type` emits an onboarding proposal (heading-based type id, markers, observed
element kinds). Best-effort extraction proposes field names, values, and definitions. Studio
asks the reviewer to confirm or edit that schema; approval persists a tenant type and draft
contract so the next document of that type classifies and extracts. Platform `modeled` status
still requires a reviewed pack and `_BINDINGS` entry. See
[`document-type-taxonomy.md`](document-type-taxonomy.md) for the full flow.

### Phased services and gates

1. **M1:** capture correction, adjudication, and blind-audit evidence in the final event format. This is implemented.
2. **M4:** candidate-draft foundation is implemented: immutable draft records
   can be derived from GOLD correction/adjudication evidence only when stored
   consent and explicit permission allow it. Type-cell drafts are bound to the
   source package's document type. Label/dataset registries, OIDC review and
   adjudication surface remain later M4 increments. Candidate drafting may be
   assisted; attribution and eligibility are deterministic checks.
3. **M5:** evaluation runner, statistical evaluation, calibration registry, release/promotion service, canary control, monitoring, tripwires, rollback, and daily improvement ledger.
4. **After M5:** evidence-gated monthly specialist-model candidate window. Fine-tuning is episodic consolidation, never online updates.

The evaluation registry will keep five separate, lineage-grouped sets: development, regression bank, sealed acceptance, blind production audit, and challenge sets. The candidate miner cannot read sealed acceptance or canary data. An insufficient sample yields `inconclusive`; the incumbent stays active.

Promotion is human-approved. Demotion is automatic for custody/provenance failures, prohibited critical false acceptance, immutable-rule violations, statistically supported safety regressions, or sustained operational deterioration. A platform learning-freeze switch halts promotion while approved runtime versions continue serving.

### Data use and fine tuning

Corrections are raw material, not automatically gold labels. Adjudication assigns their quality tier; tenant consent controls whether they stay evaluation-only, can support tenant-specific training, or can support platform-element training. Cross-tenant use is restricted to explicitly permitted, de-identified element mechanics.

Fine-tuning may address bounded perception failures such as checkbox presence, OCR lines, table structure, or key-value layout. Rules, schemas, consequence policy, acceptance policy, normalization, cross-document checks, and customer access/retention policy remain versioned files and deterministic rules. A model candidate must use a versioned dataset, pass its own calibration and frozen-set evaluation, clear a cost break-even analysis, then progress through shadow and canary before any human approval.

No online weight updates are planned. Proposed operating thresholds remain configuration until representative baselines ratify them.

## Milestone boundary

- M0: durable execution foundation.
- M1: fixture baseline plus the final correction/audit evidence record.
- M4: review, adjudication, label eligibility, datasets, and candidates.
- M5: evaluation gates, promotion, replay, monitoring, and rollback.

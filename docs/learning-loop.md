# Continuous Learning and Agent Runtime

Open this file on **`main`**: [github.com/asitsahoous/idp-platform/blob/main/docs/learning-loop.md](https://github.com/asitsahoous/idp-platform/blob/main/docs/learning-loop.md). Documentation index: [README.md](README.md).

> **In plain language:** Across the IDP portfolio, strategy is three pillars (Adoption, IP, Trust). This project is the IP-pillar proving ground: a **vertical Trade Finance package** plus a **continual learning loop**. The platform processes documents, then gets better from human corrections, but only through a controlled process. The part that extracts values from documents (the runtime) never changes itself. The part that learns from mistakes (the learning plane) can only propose a change. A change goes live only after tests, two admin approvals, and a slow rollout. Portfolio mapping: [`idp-portfolio-strategy.md`](idp-portfolio-strategy.md).

## How to explain this to others

Think of the platform as a document-processing system that gets better over time, but only in controlled steps.

- **M0: Safe foundation.** Every document job is recorded permanently, cannot be processed twice by accident, and can resume if a worker crashes. Nothing gets lost, and there is a full history of what happened. See [`m0-durable-execution-foundation.md`](m0-durable-execution-foundation.md).
- **M1: First working version.** It handles one document type from start to finish, a Bill of Lading. It also starts saving every human correction in a clean, permanent format, so that feedback is usable later even though nothing learns from it yet. See [`m1-vertical-slice-baseline.md`](m1-vertical-slice-baseline.md).
- **M2: Reusable building blocks.** Instead of writing separate logic for every document, it uses 8 general skills, such as reading tables, key-value pairs, checkboxes, and handwriting. Each document type then adds only its own specific rules. When something goes wrong, this structure shows whether the fault lies in a general skill, a document-specific setting, or a business rule. See [`m2-element-harness-attribution.md`](m2-element-harness-attribution.md).
- **M3: Multi-document packets.** Real shipments come as bundles, so this phase splits and tracks them. It records which document type each part is and which page numbers it covers. It also checks that the pieces match each other, such as an invoice amount matching a letter of credit. See [`m3-packet-classification-segmentation.md`](m3-packet-classification-segmentation.md).
- **M4: Human review and learning data.** Reviewers check and fix extracted fields in a review screen. Admins then mark those fixes as trusted or not. The trusted fixes become training examples, grouped into dataset snapshots. Suggested improvements are saved as drafts only. Nothing goes live from this phase. See [`m4-adjudication-flywheel-candidates.md`](m4-adjudication-flywheel-candidates.md).
- **M5: Safe promotion of improvements.** A suggested improvement must pass a held-out test set, and two different admins must approve it. It then rolls out slowly, first to a small share of traffic, with the ability to roll back. If something goes wrong, it is automatically pulled back. A freeze switch can stop all changes at once. Everything is logged in a tamper-evident audit trail. See [`m5-evaluation-gates-promotion-ops.md`](m5-evaluation-gates-promotion-ops.md).
- **After M5: Model training (later).** Only if the data supports it, the system could train a specialist model on a monthly schedule. It would have to beat the current version on cost and accuracy before going live. There is no live, continuous training.

**One-line summary:** M0 keeps the records safe, M1 gets the first document working, M2 and M3 make it general and handle bundles, M4 collects trusted human corrections, and M5 lets improvements go live only after testing, approval, and gradual rollout.

## Picture of the whole pipeline

This is the boxed architecture diagram to walk people through. Left side is the **runtime** that processes documents. Right side is the **learning plane** that proposes improvements. The two sides only meet at pinned, approved artifacts.

```mermaid
flowchart TB
    subgraph Intake["1. Intake"]
        User[User / operator]
        Studio[Studio playground]
        API[API]
        User --> Studio --> API
    end

    subgraph Runtime["2. Runtime plane — named graph nodes, not a free-running agent"]
        direction TB
        Graph[LangGraph package workflow]
        Classify[Classify document type]
        Segment[Segment pages]
        Parse[ParserGateway]
        Extract[Extract with skills and cells]
        Validate[Schema, evidence, rules]
        Packet[Packet completeness and LC checks]
        ReviewGate[Human review interrupt]
        Manifest[Accepted manifest]
        Graph --> Classify --> Segment --> Parse --> Extract --> Validate --> Packet
        Packet -->|needs a person| ReviewGate
        Packet -->|clean| Manifest
        ReviewGate --> Manifest
    end

    subgraph Skills["3. Multi-skill harness pinned into the run"]
        direction LR
        E1[Table]
        E2[KeyValue]
        E3[Checkbox]
        E4[FreeText]
        E5[Presence]
        E6[Handwriting]
        E7[Text]
        E8[Derived]
        Cell[Type x element cells]
        Type[Document type contract]
    end

    subgraph Models["4. Model and parser adapters"]
        MG[ModelGateway]
        PG[ParserGateway]
        Ollama[Local Ollama]
        Docling[Docling / fixture parser]
        MG --> Ollama
        PG --> Docling
    end

    subgraph Store["5. Durable store M0"]
        DB[(PostgreSQL runs, events, leases, outbox)]
        Artifacts[(SHA-256 artifacts)]
        CP[(LangGraph checkpoints)]
    end

    subgraph Learning["6. Learning plane — cannot write the live runtime"]
        Evidence[Save correction evidence]
        HITL[Field review and adjudication]
        Labels[Gold / reviewed labels]
        Dataset[Dataset snapshot]
        Candidate[Draft candidate]
        Eval[Held-out evaluation]
        Approve[Two admin approvals]
        Release[Shadow then canary then active]
        Evidence --> HITL --> Labels --> Dataset --> Candidate --> Eval --> Approve --> Release
    end

    API --> Graph
    Extract --> Skills
    Extract --> MG
    Parse --> PG
    Graph --> Store
    Manifest -->|if a person corrects a field| Evidence
    Release -.->|only after gates pass| Skills
```

To rebuild this on another stack, copy the files in [Copy these files to rebuild on another stack](#copy-these-files-to-rebuild-on-another-stack): skill folders, type packs, graph nodes, contracts, and SQL.

How to talk through the boxes:

1. A person uploads a packet in Studio or through the API.
2. LangGraph runs a fixed sequence of nodes: classify, segment, parse, extract, validate, packet checks, then either accept or park for review. Each node is a named step with inputs and outputs. It is not an open-ended multi-agent planner.
3. Extraction uses eight reusable skills, plus a type-specific cell, plus the document-type contract. Those three layers are hashed and pinned for that run.
4. Models and parsers are called only through gateways. A model can propose a value; schema, evidence, and rules decide whether it counts.
5. Everything durable lives in PostgreSQL, the artifact store, and checkpoints.
6. Corrections never change the live skills. They become evidence, then labels, then a dataset, then a draft candidate. Only after evaluation, two approvals, and a slow rollout can a new pin replace an old one.

## Copy these files to rebuild on another stack

This section is for a platform developer who wants to recreate the same IDP and continual-learning harness on their own stack. Copy the files below. Keep the same three-layer split: **platform element skill** (generic), **type × element cell** (one type, one skill), **document type contract** (schema, rules, traps). Do not merge those layers.

GitHub links below are relative to this repo. Each path is the source of truth, not a paraphrase.

### 1. Agent system context (the graph, not a free agent)

The runtime is a named LangGraph with bounded nodes. Copy these files to reconstruct the agent context:

| What it is | File | Copy this |
|---|---|---|
| Graph nodes, edges, review interrupt, `PipelineState` | [`src/idp_platform/runtime/pipeline.py`](../src/idp_platform/runtime/pipeline.py) | Node sequence: `extract` → `validate` → `verify` → optional `retry` → `rules` → `rollup` → optional `prepare_review` / `review_gate` / `apply_review` → `manifest`. The interrupt payload is `{review_case_id, run_id, exception_fields}`. |
| Worker, lease, resume | [`src/idp_platform/runtime/worker.py`](../src/idp_platform/runtime/worker.py) | How a run is claimed, fenced, invoked, parked, and resumed. |
| Graph version pins | [`src/idp_platform/runtime/graph_registry.py`](../src/idp_platform/runtime/graph_registry.py) | Graph artifact digest and LangGraph version that a worker must match. |
| Fenced checkpoints | [`src/idp_platform/runtime/checkpointer.py`](../src/idp_platform/runtime/checkpointer.py) | Lease token checked on every checkpoint write. |
| Classification and segmentation stages | [`src/idp_platform/runtime/packet_stages.py`](../src/idp_platform/runtime/packet_stages.py) | Stage dispositions and rollup precedence. |
| Intake routing | [`src/idp_platform/runtime/intake_router.py`](../src/idp_platform/runtime/intake_router.py) | How an upload becomes a packet or package. |
| Unknown-type onboarding | [`src/idp_platform/runtime/type_onboarding.py`](../src/idp_platform/runtime/type_onboarding.py) | `propose_document_type` when no profile matches. |
| Model field system prompt | [`src/idp_platform/providers/domain_harness.py`](../src/idp_platform/providers/domain_harness.py) (`_MODEL_FIELD_SYSTEM_PROMPT`) | The only production field-extraction prompt. Models propose JSON; schema and rules decide. |
| Evaluation system prompt | [`src/idp_platform/evaluation/runner.py`](../src/idp_platform/evaluation/runner.py) (`_EVAL_SYSTEM_PROMPT`) | Held-out evaluation is a proposal, not a production decision. |
| Model gateway | [`src/idp_platform/providers/model_gateway.py`](../src/idp_platform/providers/model_gateway.py) | All model calls go through this port. |
| Parser gateway | [`src/idp_platform/providers/parser_gateway.py`](../src/idp_platform/providers/parser_gateway.py) | All parse output goes through this port. |

Node names to keep if you rebuild the graph: `extract`, `validate`, `verify`, `retry`, `rules`, `rollup`, `failed`, `prepare_review`, `review_gate`, `apply_review`, `manifest`.

### 2. Logical definition files (typed contracts)

These Python contracts are the logical schema. Port them first if you are not using this codebase:

| Contract | File | What it defines |
|---|---|---|
| Element kinds and field contracts | [`src/idp_platform/contracts/domain.py`](../src/idp_platform/contracts/domain.py) | `Table`, `KeyValue`, `CheckboxMarks`, `FreeText`, `Presence`, `Handwriting`, `Text`, `Derived`; `ElementContract`; `RetryPolicy`; `DomainHarness` |
| Package status, acceptance, governance | [`src/idp_platform/contracts/base.py`](../src/idp_platform/contracts/base.py) | Run status, acceptance states, governance status |
| Learning evidence | [`src/idp_platform/contracts/learning.py`](../src/idp_platform/contracts/learning.py) | Event kinds, reason codes, adjudication, consent |
| Field review | [`src/idp_platform/contracts/field_review.py`](../src/idp_platform/contracts/field_review.py) | Occurrence, decision, adjudication actions |
| Labels and datasets | [`src/idp_platform/contracts/datasets.py`](../src/idp_platform/contracts/datasets.py) | Label eligibility and `label_set_sha256` |
| Packet and stages | [`src/idp_platform/contracts/packet.py`](../src/idp_platform/contracts/packet.py) | Packet documents, completeness, comparison findings |
| Review gate | [`src/idp_platform/contracts/review.py`](../src/idp_platform/contracts/review.py) | Review case and resume payload |
| Canonical type taxonomy | [`src/idp_platform/domains/document_types.py`](../src/idp_platform/domains/document_types.py) | Recognized vs modeled types and classification markers |
| Element registry | [`src/idp_platform/elements/__init__.py`](../src/idp_platform/elements/__init__.py) | How skill folders are loaded and pinned |
| Element executors | [`src/idp_platform/elements/executors.py`](../src/idp_platform/elements/executors.py) | Table, derived, presence, checkbox, text, handwriting, free-text |

### 3. Platform element skills (copy the whole folder)

Each skill folder is one reusable capability. Copy `SKILL.md`, `element_manifest.json`, `errors.md`, and `CHANGELOG.md`. Do not put document-type field names or tenant data in these files.

| Skill | Folder |
|---|---|
| Table | [`src/idp_platform/elements/table/v1/`](../src/idp_platform/elements/table/v1/) — [SKILL.md](../src/idp_platform/elements/table/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/table/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/table/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/table/v1/CHANGELOG.md) |
| KeyValue | [`src/idp_platform/elements/key_value/v1/`](../src/idp_platform/elements/key_value/v1/) — [SKILL.md](../src/idp_platform/elements/key_value/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/key_value/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/key_value/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/key_value/v1/CHANGELOG.md) |
| CheckboxMarks | [`src/idp_platform/elements/checkbox_marks/v1/`](../src/idp_platform/elements/checkbox_marks/v1/) — [SKILL.md](../src/idp_platform/elements/checkbox_marks/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/checkbox_marks/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/checkbox_marks/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/checkbox_marks/v1/CHANGELOG.md) |
| FreeText | [`src/idp_platform/elements/free_text/v1/`](../src/idp_platform/elements/free_text/v1/) — [SKILL.md](../src/idp_platform/elements/free_text/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/free_text/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/free_text/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/free_text/v1/CHANGELOG.md) |
| Presence | [`src/idp_platform/elements/presence/v1/`](../src/idp_platform/elements/presence/v1/) — [SKILL.md](../src/idp_platform/elements/presence/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/presence/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/presence/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/presence/v1/CHANGELOG.md) |
| Handwriting | [`src/idp_platform/elements/handwriting/v1/`](../src/idp_platform/elements/handwriting/v1/) — [SKILL.md](../src/idp_platform/elements/handwriting/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/handwriting/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/handwriting/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/handwriting/v1/CHANGELOG.md) |
| Text | [`src/idp_platform/elements/text/v1/`](../src/idp_platform/elements/text/v1/) — [SKILL.md](../src/idp_platform/elements/text/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/text/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/text/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/text/v1/CHANGELOG.md) |
| Derived | [`src/idp_platform/elements/derived/v1/`](../src/idp_platform/elements/derived/v1/) — [SKILL.md](../src/idp_platform/elements/derived/v1/SKILL.md), [element_manifest.json](../src/idp_platform/elements/derived/v1/element_manifest.json), [errors.md](../src/idp_platform/elements/derived/v1/errors.md), [CHANGELOG.md](../src/idp_platform/elements/derived/v1/CHANGELOG.md) |

### 4. Document type packs (logical definitions per type)

A type pack is the document-type contract. The Bill of Lading pack is the complete example. Copy its layout, then swap in your own schema and rules.

**Complete example — Bill of Lading v1** ([folder](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/)):

| File | Role |
|---|---|
| [SKILL.md](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/SKILL.md) | Type extraction procedure the graph reads and never writes |
| [schema.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/schema.json) | Field names, types, requiredness |
| [rules.md](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/rules.md) | Deterministic business rules |
| [traps.md](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/traps.md) | Known false positives |
| [errors.md](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/errors.md) | Governed error catalog |
| [element_contract.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/element_contract.json) | Which field uses which element skill |
| [retry_policy.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/retry_policy.json) | Bounded retries |
| [routing_profile.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/routing_profile.json) | Model / fixture routing |
| [cells/table.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/cells/table.json) | Table column map for this type |
| [cells/text.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/cells/text.json) | Text anchors |
| [cells/presence.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/cells/presence.json) | Stamp / signature presence |
| [cells/derived.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/cells/derived.json) | Derived formulas |
| [fixture_parse_artifact.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/fixture_parse_artifact.json) | Offline parse fixture |
| [fixture_expected_extraction.json](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/fixture_expected_extraction.json) | Golden extraction |
| [README.md](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/README.md) | Pack overview |
| [CHANGELOG.md](../src/idp_platform/domains/trade_finance/bill_of_lading/v1/CHANGELOG.md) | Version history |

**Other modeled type packs** (same layout; start from `schema.json`, `element_contract.json`, `SKILL.md`):

- Certificate of origin: [`trade_finance/certificate_of_origin/v1/`](../src/idp_platform/domains/trade_finance/certificate_of_origin/v1/)
- Commercial invoice: [`trade_finance/commercial_invoice/v1/`](../src/idp_platform/domains/trade_finance/commercial_invoice/v1/)
- Documentary credit: [`trade_finance/documentary_credit/v1/`](../src/idp_platform/domains/trade_finance/documentary_credit/v1/)
- Insurance document: [`trade_finance/insurance_document/v1/`](../src/idp_platform/domains/trade_finance/insurance_document/v1/)
- Packing list: [`trade_finance/packing_list/v1/`](../src/idp_platform/domains/trade_finance/packing_list/v1/)
- Certificate of insurance: [`insurance/certificate_of_insurance/v1/`](../src/idp_platform/domains/insurance/certificate_of_insurance/v1/)
- Unclassified fallback: [`trade_finance/unclassified/v1/`](../src/idp_platform/domains/trade_finance/unclassified/v1/)

**Cross-document rule catalogs:**

- Trade finance LC rules: [`domains/rule_catalogs/trade_finance/ucp_isbp_lc_v1/`](../src/idp_platform/domains/rule_catalogs/trade_finance/ucp_isbp_lc_v1/)
- Healthcare claim scrub (second sector example): [`domains/rule_catalogs/healthcare/claim_scrub_v1/`](../src/idp_platform/domains/rule_catalogs/healthcare/claim_scrub_v1/)

### 5. Database schemas (SQL to copy)

Apply in version order. Each file is append-oriented; later files add learning and promotion tables without rewriting earlier ones.

| Phase | Migration | Tables / purpose |
|---|---|---|
| M0 | [`001_initial.sql`](../src/idp_platform/storage/migrations/001_initial.sql) | `package_runs`, `execution_events` (append-only), `outbox_events` |
| M0 | [`002_outbox_claim_fencing.sql`](../src/idp_platform/storage/migrations/002_outbox_claim_fencing.sql) | Outbox claim tokens and fencing |
| M0 | [`003_execution_context.sql`](../src/idp_platform/storage/migrations/003_execution_context.sql) | Pinned execution context JSON |
| M1 | [`004_learning_evidence.sql`](../src/idp_platform/storage/migrations/004_learning_evidence.sql) | `learning_evidence_events` |
| M1 | [`005_review_gate.sql`](../src/idp_platform/storage/migrations/005_review_gate.sql) | Review gate records |
| M1 | [`006_attempt_ledger.sql`](../src/idp_platform/storage/migrations/006_attempt_ledger.sql) | Attempt ledger |
| M3 | [`007_packet_foundation.sql`](../src/idp_platform/storage/migrations/007_packet_foundation.sql) | Packets and packet documents |
| M3 | [`008_document_stage_records.sql`](../src/idp_platform/storage/migrations/008_document_stage_records.sql) | Classification / segmentation stage records |
| M4 | [`009_learning_candidates.sql`](../src/idp_platform/storage/migrations/009_learning_candidates.sql) | Draft learning candidates |
| M3 | [`010_packet_comparison_findings.sql`](../src/idp_platform/storage/migrations/010_packet_comparison_findings.sql) | Cross-document findings |
| M5 | [`011_evaluation_runs.sql`](../src/idp_platform/storage/migrations/011_evaluation_runs.sql) | Held-out evaluation runs |
| M4 | [`012_field_review.sql`](../src/idp_platform/storage/migrations/012_field_review.sql) | Occurrences, decisions, adjudications |
| M4 | [`013_learning_labels_datasets.sql`](../src/idp_platform/storage/migrations/013_learning_labels_datasets.sql) | Labels and dataset snapshots |
| M4 | [`014_hitl_annotations.sql`](../src/idp_platform/storage/migrations/014_hitl_annotations.sql) | HITL annotation regions |
| M4 | [`015_pattern_memory.sql`](../src/idp_platform/storage/migrations/015_pattern_memory.sql) | Pattern memory proposals |
| M5 | [`016_release_promotion.sql`](../src/idp_platform/storage/migrations/016_release_promotion.sql) | Releases, approvals, events, freezes |
| M5 | [`017_routing_decisions.sql`](../src/idp_platform/storage/migrations/017_routing_decisions.sql) | Shadow / canary routing decisions |
| M5 | [`018_retention_policies.sql`](../src/idp_platform/storage/migrations/018_retention_policies.sql) | Retention policy records |
| M5 | [`019_calibration_reports.sql`](../src/idp_platform/storage/migrations/019_calibration_reports.sql) | Calibration reports |
| M4 | [`020_learning_candidate_document_type.sql`](../src/idp_platform/storage/migrations/020_learning_candidate_document_type.sql) | Candidate document-type binding |
| M5 | [`021_improvement_ledger.sql`](../src/idp_platform/storage/migrations/021_improvement_ledger.sql) | Daily improvement ledger |
| Types | [`022_tenant_document_types.sql`](../src/idp_platform/storage/migrations/022_tenant_document_types.sql) | Tenant-modeled types |
| Learning | [`023_tenant_learning_overlays.sql`](../src/idp_platform/storage/migrations/023_tenant_learning_overlays.sql) | Tenant learning overlays |

DDL is also written out, with gates, in the phase pages: [M0](m0-durable-execution-foundation.md), [M1](m1-vertical-slice-baseline.md), [M2](m2-element-harness-attribution.md), [M3](m3-packet-classification-segmentation.md), [M4](m4-adjudication-flywheel-candidates.md), [M5](m5-evaluation-gates-promotion-ops.md).

### 6. Suggested copy order

1. Logical contracts (`contracts/*.py`, `document_types.py`).
2. SQL migrations 001–023, in order.
3. Eight element skill folders.
4. One complete type pack (Bill of Lading) including cells.
5. Agent graph (`pipeline.py`) and worker / checkpointer / gateways.
6. System prompts in `domain_harness.py` and `evaluation/runner.py`.
7. Remaining type packs and rule catalogs.

Keep the invariant: the graph **reads** skill files, cells, and schemas. Only an approved M5 release may change which digest is pinned. The learning plane never writes those files at runtime.

The rest of this page is the technical design. Each phase also has its own full specification, linked above, which includes the same simple summary at the top.

This design follows the supplied Harness Architecture §§7–9 and Implementation Blueprint §14. It keeps learning outside the deterministic package runtime. The runtime only reads approved, pinned artifacts; the learning plane creates candidates and can move a pin only through a governed release.

## Agent runtime

The platform uses LangGraph as a durable, explicit workflow runtime. Each node has a named responsibility, inputs, outputs, and bounded retry behavior. PostgreSQL checkpoints graph state; the separate business tables, append-only execution events, transactional outbox, execution leases, and immutable artifact store remain authoritative for package lifecycle and audit history.

Models are called only through `ModelGateway`. A model can propose schema-bound values, but deterministic schema validation, evidence checks, and domain rules decide whether the result can advance. The graph does not let a model edit domain contracts, policies, or its own workflow. Human review is a defined graph state/interrupt on the LangGraph checkpoint thread, not an autonomous agent escalation.

The default local path is deterministic and uses fixture providers. Ollama with local models (such as Qwen3.5 4B) and Docling parse adapters are supported behind explicit gateway interfaces (`ModelGateway`, `ParserGateway`) for offline evaluation and live intake; no hosted cloud model is configured by default.

## Learning loop

The complete learning plane is intentionally phased across platform milestones. Correction evidence starts in M1; its consumers and downstream governance arrive in subsequent milestones. This prevents early corrections from being recorded in an incomplete format and later being impossible to use safely.

### M1 capture: unified evidence format

`POST /v1/packages/{run_id}/learning-evidence` stores an immutable correction, adjudication, or blind-audit event with idempotency protection. Its fixed record includes:

- package/run and document identifiers, field/element/type context, layout and source family;
- original and corrected values, marked as source truth, business-normalized value, or reviewer disposition;
- source page, evidence regions, optional crop reference, reason code, and the exception that triggered review or `blind_audit`;
- reviewer, time, adjudication status, tenant consent state, permission scope, and provenance.

Creating this event also adds a `LEARNING_EVIDENCE_CAPTURED` entry to the package's append-only execution history. Capture alone has no path to prompts, rules, routing, retrieval, calibration, candidate generation, or model training.

### M2 element harness and attribution layers

The element-harness registry establishes the three-layer contract structure required for modular learning:

1. **Platform element skills:** 8 reusable capability snapshots (`Table`, `KeyValue`, `CheckboxMarks`, `FreeText`, `Presence`, `Handwriting`, `Text`, `Derived`) with pinned version digests and `errors.md` history.
2. **Type-by-element cells:** narrow, scoped guidance and executor parameters for one element in one document type (e.g., column mappings or derived field formulas).
3. **Document type contracts:** schema definition, requiredness, normalization, and business validation rules.

The registry resolves all three and pins their SHA-256 digests into the package execution context. In the learning loop, this enables precise attribution: when a field extraction is corrected, triage attributes the failure to the exact layer that failed—generic element mechanics, type-cell behavior, or document-type business rules. M2 also defines the `ParserGateway` boundary to isolate parser output from downstream extraction.

### M3 classification, segmentation, and packet records

M3 extends the platform from single-document parse slices to multi-document packets and explicit pre-extraction stages:

- **Stage records:** immutable, append-only classification and segmentation stage records (`KNOWN`, `UNKNOWN`, `AMBIGUOUS`, `FAILED`, `INCOMPLETE`) tied to durable source artifact references and 1-based original page indices.
- **Packet completeness and verification:** multi-document packet lifecycle and set-scoped verification (e.g., Letter of Credit cross-document comparison rules).

In the learning loop, M3 ensures that:
- Misclassification errors are attributed to document-type classification markers and taxonomy onboarding rather than extraction rules.
- Multi-page document boundary errors are captured as segmentation evidence with exact physical page bounds.
- Cross-document verification discrepancies produce reviewer context examples without altering deterministic packet rules.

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

For a simple walkthrough of each phase, use [How to explain this to others](#how-to-explain-this-to-others) at the top of this page.

Detailed specifications, skill file inventories, gates, and complete database & API schemas are documented in dedicated phase specifications:
- **M0 Specification:** [`m0-durable-execution-foundation.md`](m0-durable-execution-foundation.md)
- **M1 Specification:** [`m1-vertical-slice-baseline.md`](m1-vertical-slice-baseline.md)
- **M2 Specification:** [`m2-element-harness-attribution.md`](m2-element-harness-attribution.md)
- **M3 Specification:** [`m3-packet-classification-segmentation.md`](m3-packet-classification-segmentation.md)
- **M4 Specification:** [`m4-adjudication-flywheel-candidates.md`](m4-adjudication-flywheel-candidates.md)
- **M5 Specification:** [`m5-evaluation-gates-promotion-ops.md`](m5-evaluation-gates-promotion-ops.md)
- **Standing contracts (Drive extract):** [`standing-contracts.md`](standing-contracts.md)
- **Drive → GitHub map:** [`drive-derived.md`](drive-derived.md)
- **Four-score grouping:** [`evaluation-scorecard.md`](evaluation-scorecard.md)

1. **M0 (Durable Execution & Audit Foundation):** PostgreSQL 17 checkpoints, append-only execution events (`LEARNING_EVIDENCE_CAPTURED`, `EXECUTION_COMPLETED`), transactional outbox, lease/fencing, and SHA-256 artifact storage. Provides the immutable audit trail, idempotency guarantees, and run execution-context snapshots required for complete lineage. See [`m0-durable-execution-foundation.md`](m0-durable-execution-foundation.md).
2. **M1 (Vertical Slice Baseline & Evidence Capture):** Single-type workflow baseline (Bill of Lading) and the unified, append-only `learning-evidence` capture contract (`POST /v1/packages/{run_id}/learning-evidence`). Captures reviewer corrections, reasons, evidence regions, consent states, permission scopes, and provenance before any downstream learning services exist. See [`m1-vertical-slice-baseline.md`](m1-vertical-slice-baseline.md).
3. **M2 (Element Harness, Declarative Contracts & Attribution Layers):** Reusable element harness registry, 8 platform element skills, and type-by-element cells with pinned digests in execution context. Separates generic element mechanics from type semantics so candidate mining and triage can attribute corrections to the exact layer that failed. Defines the `ParserGateway` boundary to isolate parser output. See [`m2-element-harness-attribution.md`](m2-element-harness-attribution.md).
4. **M3 (Classification, Segmentation, Packet Records & Cross-Document Verification):** Immutable classification and segmentation stage records with original 1-based page indices, multi-document packet completeness, and cross-document verification (LC packet checks). In the learning loop, isolates classification and page boundary errors from extraction errors, and captures reviewer context for multi-document discrepancy resolution. See [`m3-packet-classification-segmentation.md`](m3-packet-classification-segmentation.md).
5. **M4 (Review Queue, Adjudication, Label Flywheel & Candidate Foundation):** Field-level HITL review surface, reviewer decisions with reason codes, administrative adjudication (GOLD, REVIEWED, WEAK, EXCLUDED, CONFLICTED), immutable label creation (CORRECT + GOLD/REVIEWED), dataset snapshots with sorted label digests (`label_set_sha256`), tenant consent and permission enforcement, and candidate draft generation across the three learning levels (`ELEMENT_SKILL`, `TYPE_ELEMENT_CELL`, `DOCUMENT_TYPE`) and pattern memory proposals. See [`m4-adjudication-flywheel-candidates.md`](m4-adjudication-flywheel-candidates.md).
6. **M5 (Evaluation Gates, Promotion, Shadow/Canary Routing, Rollback & Operations):** Held-out evaluation runner with server-side outcome determination (PASS, FAIL, INCONCLUSIVE), statistical evaluation (critical escape veto, downstream decision correctness, minimum stratum size), calibration verification (ECE ≤ 0.10, samples ≥ 50, age ≤ 30 days), dual-admin approval, governed release state machine (`DRAFT`, `EVALUATED`, `INCONCLUSIVE`, `APPROVED`, `SHADOW`, `CANARY`, `ACTIVE`, `ROLLED_BACK`, `DEMOTED`), deterministic hash-bucket canary routing (0–25%), automatic `INVALID_PIN` demotion, tripwires, emergency platform learning freeze, daily improvement ledger, and hash-chained audit export. See [`m5-evaluation-gates-promotion-ops.md`](m5-evaluation-gates-promotion-ops.md).
7. **After M5 (Fine-Tuning Loop & Model Candidates):** Evidence-gated monthly specialist-model training windows. Fine-tuning is episodic consolidation, never online updates. Group-aware splits, shadow/canary evaluation against incumbents, strict cost break-even analysis, and qualification sequence (checkbox/presence → OCR lines → table → key-value → classifier).

The evaluation registry will keep five separate, lineage-grouped sets: development, regression bank, sealed acceptance, blind production audit, and challenge sets. The candidate miner cannot read sealed acceptance or canary data. An insufficient sample yields `inconclusive`; the incumbent stays active.

Promotion is human-approved. Demotion is automatic for custody/provenance failures, prohibited critical false acceptance, immutable-rule violations, statistically supported safety regressions, or sustained operational deterioration. A platform learning-freeze switch halts promotion while approved runtime versions continue serving.

### Data use and fine tuning

Corrections are raw material, not automatically gold labels. Adjudication assigns their quality tier; tenant consent controls whether they stay evaluation-only, can support tenant-specific training, or can support platform-element training. Cross-tenant use is restricted to explicitly permitted, de-identified element mechanics.

Fine-tuning may address bounded perception failures such as checkbox presence, OCR lines, table structure, or key-value layout. Rules, schemas, consequence policy, acceptance policy, normalization, cross-document checks, and customer access/retention policy remain versioned files and deterministic rules. A model candidate must use a versioned dataset, pass its own calibration and frozen-set evaluation, clear a cost break-even analysis, then progress through shadow and canary before any human approval.

No online weight updates are planned. Proposed operating thresholds remain configuration until representative baselines ratify them.

## Milestone boundary

- M0: Safe foundation: durable execution, append-only event log, and checkpointing.
- M1: First working version: fixture baseline plus the final correction/audit evidence record.
- M2: Reusable building blocks: element harness registry, platform element skills, type-by-element cells, and parser boundary.
- M3: Multi-document packets: classification, segmentation, immutable stage records, packet workflow, and packet-level verification.
- M4: Human review and learning data: review queue, adjudication, label eligibility, dataset snapshots, pattern memory, and candidate drafting.
- M5: Safe promotion: evaluation runner, statistical gates, release promotion, canary/shadow routing, tripwires, rollback, and operations.

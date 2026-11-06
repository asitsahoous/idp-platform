# Application Completion Plan

## Completion definition

The platform is complete when it provides a secure, observable, sector-neutral document-processing runtime with an extension contract for new domain packs, and the complete Trade Finance proving path meets its durability, governance, evaluation, and operational gates. It does not mean pre-writing contracts for every industry.

## Phase 0 — Locked implementation boundaries

### Allowed APIs and patterns

- `StateGraph`, `interrupt`, `Command(resume=...)`, `graph.get_state`, and synchronous durability are the only LangGraph execution patterns. See `src/idp_platform/runtime/pipeline.py` and `runtime/worker.py`.
- `PostgresSaver` is wrapped by `FencedPostgresSaver`; every checkpoint write stays in its lease-validation transaction. See `runtime/checkpointer.py`.
- Package lifecycle, outbox, review, and attempts use PostgreSQL transactions plus current fencing tokens. Copy `storage/execution_repository.py` and migrations `001`–`006`.
- Parser/model implementations are ports. Copy `providers/parser_gateway.py` and `providers/model_gateway.py`; never hardwire a provider into graph code.

### Guards

- Never fresh-invoke initial input into an existing graph thread.
- Never put a business side effect in the same node before `interrupt`.
- Never use broad list-append reducers for durable state.
- Never trust tenant, reviewer, consent, or permission claims from request headers/body for remotely exposed operation.
- Never auto-adopt an interrupted external-provider invocation without an idempotency key or unknown-result reconciliation.

## Phase 1 — M0 acceptance, CI, and operations

Implement executable checks for duplicate intake, concurrent lease acquisition, stale checkpoint fencing, kill/restart recovery, park/resume races, and attempt-ledger replay. Add CI, locked dependency enforcement, migration checks, structured logs, health/readiness, request correlation, and backup/restore documentation.

Exit: failure modes are reproducible and required before integration.

## Phase 2 — M2 sector-neutral elements and parser framework

Extract fixture operations into reusable element contracts, configurable field-attempt budgets, parser capability declarations, and a domain-pack registry. Add a second synthetic domain without changing the shared graph. Add a sandboxed local PDF/image parser only after file limits, type sniffing, resource bounds, and provenance mapping exist.

Exit: two synthetic domain packs run through the same pinned runtime.

## Phase 3 — M3 package and Trade Finance packet workflow

Add classification, segmentation, document records/results, packet completeness policies, and set-scoped deterministic comparisons. Implement the first Letter-of-Credit packet as an exception-first workflow.

Exit: partial packets preserve document results, identify missing items, and trace discrepancies to evidence and rule versions.

## Phase 4 — Evaluation, routing, and local models

Create immutable evaluation manifests, independent correctness/grounding/completeness/decision/cost metrics, routing configuration, and fail-closed uncalibrated confidence. Wire loopback Ollama only through the model port with provider attempt and cost records.

Exit: routes are reproducibly compared on held-out data; no uncalibrated result auto-accepts.

## Phase 5 — M4 secure review and learning ingestion

Add OIDC identity, tenant/role authorization, field-occurrence review decisions, corrections, revalidation, adjudication, and a review surface. Make evidence eligibility derive from authority, consent, permission, lineage, and revocation. Add label, dataset, and candidate registries without a direct mutation path to runtime.

Exit: a correction is attributable, evidence-grounded, consent-gated, and linked through candidate lineage.

## Phase 6 — M5 promotion, observability, and deployment

Build immutable candidate snapshots, held-out evaluation, approval, shadow/canary releases, rollback, tripwire demotion, monitoring, retention, recovery, and local deployment packaging. Add cloud adapters only after local security/operations gates pass.

Exit: a candidate is promoted and rolled back with evidence, while custody/safety tripwires demote it automatically.

## Git integration sequence

```text
main
└── durability/state/fixture/grounding/ledger chain
    ├── Phase 1 acceptance + CI
    ├── Phase 2 elements + parser
    ├── Phase 3 packet workflow
    ├── Phase 4 evaluation + routing
    ├── Phase 5 review + learning
    └── Phase 6 operations + deployment
```

Only independent documentation, fixtures, and non-overlapping domain packs run in parallel. Graph topology, state, worker, persistence, and ordered migrations keep one owner at a time.

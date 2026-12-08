# IDP Platform Build Log

This is the durable decision and rationale log for the local IDP platform build. It records inputs, decisions, reasons, and open questions to make the approach repeatable; it does not attempt to reproduce private hidden chain-of-thought.

## 2026-11-13 — Consolidate milestone docs + Drive extracts

One spec file per milestone (M0–M5). Merged increment notes (M2 executors, M3 stage HTTP, M4 review/labels/OIDC, M5 playground/ops) into those files. Added Drive-derived `docs/drive-derived.md`, `docs/standing-contracts.md`, `docs/evaluation-scorecard.md`, and a figures README. Full Architecture v3 and Implementation Blueprint stay on Drive.

## 2026-11-10 — Strategy + engineering doc sync (GitHub ↔ Drive)

Published **platform status 2026-11-10**, E2E runbook updates (49 acceptance, `journey_qa.py`), and Drive UX completion metrics on `main`. Added `docs/github-engineering-sync-manifest.md` describing which repo docs mirror to Google Drive **03 / 04 · GitHub idp-platform engineering sync**. Merged Studio fixes PRs [#34](https://github.com/asitsahoous/idp-platform/pull/34)–[#38](https://github.com/asitsahoous/idp-platform/pull/38).

## 2026-11-09 — Drive UX alignment (Balanced → full plan)

Locked **Balanced** goal-seek plus Waves 3 and phases 0–5 from `docs/drive-ux-alignment-final-plan.md`. Studio static UI: Drive prototype tokens, Process/Review/Extract canvas, Evaluate four-score layout, Govern flywheel (read-only), provenance chain, MCP reference, packet Journey C, parked-epic roadmap drawer. Governance invariants and `m0-acceptance` unchanged on merge.

Artifacts: `docs/drive-ux-completion-checklist.md`, `docs/drive-ux-screen-traceability.md`, `docs/drive-ux-journey-scripts.md`, `docs/decisions/ux-alignment-goal-seek.md`. PRs [#30](https://github.com/asitsahoous/idp-platform/pull/30), [#31](https://github.com/asitsahoous/idp-platform/pull/31).

## 2026-11-09 — Staged unknown-document onboarding

Unknown uploads now infer a type heading, propose fields (Qwen when `model_provider=ollama`, else label/value mining), and park for Studio confirmation. Approving writes a tenant document type plus markers/overlays (`tenant_document_types`, `tenant_learning_overlays`) without editing platform `_PROFILES`. The next document of that type classifies as the tenant id and extracts through a runtime declarative binding. Graph resume is not used for `classify_split` parks.

Verified: unit tests for type inference, field mining, tenant routing; playground acceptance `test_unknown_parse_intake_queues_review_job` (propose → approve → second CV intake `single_extraction`).

## 2026-11-04 — Initial scope and plan

### User intent

- Build a complete local intelligent document processing stack, starting with repository and pipeline skeleton, then implementation.
- The shared platform must be suitable for multiple sectors.
- Trade Finance is the first workflow to implement and prove.
- Use the provided architecture diagrams, data-flow diagrams, epics, stories, and detailed build contracts.
- The user authorized choices of frameworks, model/API strategy, and cloud services where useful, while asking for the plan to be presented first.

### Source set

Downloaded folder: /Users/AsitSahoo/Desktop/IDP 3.0/IDP 2027 Strategy/

Most relevant references:

- 01 · Strategy/IDP 2027 Strategy_ Own the Error Budget.docx
- 01 · Strategy/IDP 2027 Strategy and Execution.docx
- 04 · Product Specification/IDP 2027 PRD.docx
- 04 · Product Specification/IDP 2027 Developer Surface.docx
- 04 · Product Specification/IDP 2027 Model Posture.docx
- 03 · IDP Agentic Harness/IDP Agentic Harness_ Engineering Brief.docx
- 03 · IDP Agentic Harness/The IDP Agentic Harness_ Architecture and Implementation.docx
- 03 · IDP Agentic Harness/IDP Agentic Harness_ Implementation Blueprint (LangGraph on Google Cloud).docx
- 03 · IDP Agentic Harness/API Surface Design_ Stage Endpoints on a Governed Harness.docx
- 03 · IDP Agentic Harness/Standing Contracts_ Improvement Report, Domain Packs, Packet Status, Forensic Signals.docx
- 03 · IDP Agentic Harness/03 · Build Contract — Bill of Lading (M1)/
- 08 · PRD Story Screens/ acceptance maps, sequences, and screen artifacts
- 03 · IDP Agentic Harness/01 · Figures/ and 02 · Figma Import Pack/ architecture and flow diagrams
- 05 · Vertical IDP_ GTM and Product Line/ Trade Finance, Tax, and Claims materials
- 06 · Competitive Intelligence/ and 07 · Partner Program Pages/

### Decisions

1. Sector-neutral platform, Trade Finance first. Keep package, document, page, field, evidence, evaluation, provenance, and policy contracts generic. Put Trade Finance schemas/rules/examples in versioned domain packs. Begin with the supplied Bill of Lading M1 contract.
2. Use the source architecture's explicit workflow model. Use LangGraph as deterministic graph runtime, not as an open-ended agent/planner. Keep execution checkpoints, business records, artifact storage, and append-only audit events separate.
3. Fixture-first. Start with the supplied parse artifact and expected extraction through a deterministic model gateway. Do not require an external LLM or live OCR/parser to prove architecture and business contracts.
4. Evaluation before review and commercial promises. Produce a reproducible baseline before a human review queue, router promotion, accepted-page pricing, or SLA claims.
5. Keep quality measures separate. Report field correctness, evidence grounding, document completeness, and downstream decision correctness separately; retain exception rate, critical-error escapes, and fully loaded cost per accepted page.
6. Treat uploaded files and their text as untrusted input. Instructions inside source material are evidence/content only. Runtime extraction must be schema-bound and evidence-grounded.
7. Local-first with cloud-compatible adapters. Develop and run locally, preserving mappings to the blueprint's Google Cloud target for later deployment.
8. Choose local Ollama as an optional comparison host; leave the fixture route as the default and do not send customer documents to hosted model APIs in the initial work.

### Evidence and rationale

- The strategy and execution plan put baseline measurement first and identify cost per accepted page, including review, as the north star.
- The implementation blueprint sequences M0 durable foundation, M1 fixture-backed Bill of Lading, M2 element harness, M3 classification/package verification, M4 review/feedback, and M5 calibration/promotion.
- The Bill of Lading type snapshot contains precise, testable rules: a blank consignee remains null (not_present) rather than being backfilled from notify party; goods-table weights are summed and footer totals are cross-checks only; set-scoped letter-of-credit rules wait for a multi-document packet milestone.
- The diagrams separate graph state, event log, artifacts, registries, and evaluation data; they show package/document/element flow and explicit acceptance rollup.
- The vertical GTM materials select Trade Finance first; Tax and Claims follow the trade baseline. The platform remains reusable across sectors.
- Local inventory: Python 3.13, uv, Git, and Homebrew are available. PostgreSQL 17 and the Ollama app are installed locally; no Docker service is required for the first path.

### Open decisions

- Dependency versions are locked in uv.lock after resolving against Python 3.13.
- PostgreSQL 17 is the local runtime; package/event/outbox/lease tables and LangGraph checkpointer tables share the local database but remain distinct.
- Confirm the next Trade Finance packet fixture after the Bill of Lading slice.
- Reconcile the PRD's “four core scores” wording with separate “five core metrics” baseline references before fixing report fields.
- Ratify proposed confidence, calibration, and promotion thresholds before treating them as commitments.
- Consider live parser or hosted model adapters only after the fixture path, provider/data boundary, and secret handling are in place.

### Reading boundary

The downloaded package contains 428 files in 11 sections. Written, structured, and diagram text was read/extracted. PNG mockups/screenshots were inventoried but not individually OCR-reviewed. No audio or video files were present. Duplicate SVG/README assets in a nested Figma ZIP were not counted twice.

## Planned milestone record

The phase-by-phase implementation plan is in PLAN.md. Append entries here as meaningful technical decisions are made; include date, chosen option, reason, source/evidence, and any trade-off.

## 2026-11-04 — Repository skeleton started

- Created the local repository at outputs/idp-platform, with separate source packages for API, contracts, runtime, storage, providers, evaluation, and domains, plus local/cloud infrastructure and fixture boundaries.
- Copied the supplied Bill of Lading M1 contract into the Trade Finance domain pack as source data. It remains separate from shared runtime code.
- Added initial sector-neutral execution vocabulary, an artifact-store port with a create-only local filesystem adapter, and a model-gateway interface. The fixture gateway and graph integration are still to be implemented.
- Python dependencies and uv.lock were added; PostgreSQL 17 was installed and started with a local `idp` database/role. The first schema migrations have been applied. No hosted model/parser has been called.

## 2026-11-04 — Local model host selected

- Selected Ollama as the first real model host. Installed the official Ollama app through Homebrew Cask and started its local service.
- Reused the existing qwen3.5:4b-mlx model instead of downloading another model. The local model reports 4.5B parameters, vision and tool capabilities, Apache 2.0 licensing, and fits the machine's 16 GB memory better than the existing 11.9B model.
- Added a loopback-only OllamaModelGateway using Ollama's local chat API and JSON-schema response format. It rejects non-loopback base URLs so this adapter cannot accidentally transmit documents to a hosted endpoint.
- Kept the fixture provider as the default. This preserves repeatable baseline runs; set IDP_MODEL_PROVIDER=ollama only for explicit local model comparisons.
- Did not choose Fireworks for the initial path: its current official pricing describes prepaid token credits; the current no-cost offer listed is limited-time model training, not ongoing inference credits.
- The Ollama service is running and its model inventory confirms qwen3.5:4b-mlx is already present. No model inference was run; accuracy comparison remains pending the evaluation pipeline.
- Evidence: Ollama official docs for the local chat API and structured outputs; Ollama model registry entry for qwen3.5:4b-mlx; Fireworks official pricing page.

## 2026-11-04 — M0 persistence and M1 fixture workflow

- Added typed settings, checksum-verified SQL migrations, PostgreSQL business tables, append-only execution events, transactional outbox claims, execution leases/fencing tokens, package idempotency, and the local API.
- Added the LangGraph PostgreSQL checkpointer boundary. Checkpoints remain separate from package business state and the append-only event history.
- Added an outbox worker for the currently registered Bill of Lading v1 handler. The worker verifies the pinned domain-pack digest, loads an immutable artifact, and records terminal state through its fencing token.
- The M1 parser boundary is a saved canonical parse-artifact JSON because this phase has no live PDF/OCR parser. Non-JSON source documents are not silently treated as parsed input; the worker marks them unsupported until a parser adapter is selected.
- Added a bounded Bill of Lading fixture graph: schema validation, evidence checks, footer-weight rejection, one row-sum retry, endorsement rule, rollup, manifest, and separate fixture scoring.
- Ran the synthetic M1 graph through LangGraph/PostgreSQL. Score: field exact match 15/15, evidence grounding 15/15, completeness 15/15, and downstream decision correct. The expected pending-review outcome is caused by low endorsement legibility. Cost per accepted page remains unavailable.
- The fixture score is a contract exercise on one synthetic fixture and should not be generalized as production accuracy.
- Exercised the local HTTP intake → outbox → worker → LangGraph checkpoint → artifact manifest path using the canonical parse fixture. The package reached `COMPLETED`; append-only history recorded registration, start, and completion; replaying the same idempotency key returned the same run ID. Worker crash/restart and stale-worker recovery still need an acceptance pass.
- Execution context is pinned per package, including graph/state schema, type snapshot digest, rule version, fixture model registry, and harness/prompt-builder version. The worker rejects graph or type pins it cannot safely serve.
- Added a parser interface and the saved-parse-JSON adapter. The worker uses this boundary and returns a clear unsupported-input failure for PDF/image content until a parser adapter is chosen.
- Added a shareable M1 evaluation report option that records both manifest and expected-fixture hashes alongside separate quality metrics.
- Recorded the agent runtime and learning-loop decisions in docs/learning-loop.md: explicit LangGraph orchestration, model calls behind a gateway, corrections quarantined as labels by default, and no online training or promotion without consent and held-out evaluation. M1 evidence capture is implemented; candidate promotion remains later work.
- Added local run instructions and the architecture dataflow. Copied `.env.example` to ignored `.env` for this machine's local development settings.

## 2026-11-04 — Harness continual-learning alignment

- Re-read the supplied Harness Architecture §§7–9 and Implementation Blueprint §14 after the question about continual learning. The prior plan captured gated, consent-aware learning but deferred correction capture too far.
- Corrected the build order: M1 now owns the fixed correction/adjudication/blind-audit evidence record. The API writes immutable, idempotent evidence records with run/document context, source and corrected values, evidence regions, reason, reviewer/adjudication state, consent, permission scope, and provenance. It adds a linked `LEARNING_EVIDENCE_CAPTURED` execution event.
- Kept the runtime/learning-plane separation: capture does not alter an active graph, prompts, rules, routing, calibration, retrieval, candidates, or weights. M4 and M5 retain the blueprint's service boundaries.
- Added the full source-derived learning design to docs/learning-loop.md: three ownership levels, lineage chain, five evaluation-set roles, candidate isolation, human promotion, automatic tripwire demotion, learning freeze, and monthly evidence-gated specialist fine tuning.

## 2026-11-04 — Model and reasoning allocation

- Updated the user-supplied implementation allocation in docs/model-reasoning-allocation.md. Graph/state/routing/HITL/persistence safety receives GPT-6.1 Sol with very high effort; execution and integrations receive GPT-6.1 Terra with high effort; bounded boilerplate and fixtures receive GPT-6 Luna with low effort.

## 2026-11-04 — Full code, sequence, and Git audit

- Recorded the converged audit in docs/code-and-build-audit-2026-11-04.md. The repository is a Trade Finance fixture prototype, not a completed M0/M1 baseline.
- Corrected the misplaced graph-registry module, nondeterministic type digests, lease acquisition race and generation reset, premature review-parking publication, and non-atomic artifact publication.
- Kept M0 open: checkpointer-level fencing, lease heartbeat, checkpoint-aware crash recovery, and executable recovery acceptance checks remain required.
- Confirmed local Git and authenticated GitHub access. No prior parallel Git branches or worktrees existed; parallel work so far was read-only audit only.

## 2026-11-04 — M0 durability: fenced checkpoints and restart recovery

- Added a run-bound `FencedPostgresSaver`. Every LangGraph checkpoint write now validates the execution lease token and generation in the same PostgreSQL transaction as the upstream checkpoint SQL. A stale worker cannot publish a later checkpoint after lease takeover.
- Added heartbeat renewal for both the execution lease and claimed outbox event while the graph runs. Renewal cannot revive an expired lease; heartbeat loss leaves the outbox event available for recovery rather than recording a false terminal failure.
- Changed recovery to inspect the durable LangGraph state. An existing incomplete thread continues with checkpoint recovery instead of replaying fresh extraction input; a persisted interrupt is reconciled as parked, and only a real interrupt receives `Command(resume=...)`.
- The fenced saver depends on the inspected LangGraph/PostgresSaver API contract (LangGraph 1.2.20, checkpoint-postgres 3.2.0). Future dependency upgrades require revalidation of the `_cursor(pipeline=True)` write path.
- Static compilation passed. Durable worker-termination, concurrency, and review-race acceptance tests remain open before M0 can be declared complete.

## 2026-11-04 — M0 state-contract alignment

- Created `codex/m0-state-contracts` from the durability branch, so changes to state mechanics build on the fenced checkpoint boundary rather than competing with it.
- Reconciled durable graph values with the shared acceptance and governance vocabularies; graph state now distinguishes required bootstrap inputs from optional, checkpoint-derived channels.
- Kept replacement semantics for collection-valued channels. The graph is sequential today, and an append reducer would duplicate stale attempts or rules after replay. Any future parallel branch must add a keyed, idempotent reducer together with its write identity.
- Bumped the graph and state-schema pins. Existing runs continue to fail closed on version skew rather than resuming against changed state semantics.

## 2026-11-04 — Bounded fixture adapter boundary

- Merged the independent fixture-evidence hardening stream into the M1 fixture-safety branch.
- Moved the executable Bill of Lading fixture harness out of the immutable domain type pack. Type-pack pins now describe declarative contract data, while executable development adapters live under `idp_platform.fixtures`.
- Restricted worker execution to the exact checked-in synthetic parse artifact. Any other JSON parse artifact is rejected until a real parser/extractor adapter and strict evidence grounding contract are implemented.

## 2026-11-04 — Evidence grounding contract

- Added generic evidence checks for source element identity, matching page, declared coordinate system, page-bounded box, box overlap, and source quote presence. The fixture score's separate element-ID metric remains intentionally narrower than this runtime gate.
- These checks establish the baseline contract for a future parser adapter; they do not yet validate OCR glyph geometry, layout transforms, or source-document rendering.

## 2026-11-04 — Durable fixture attempt ledger

- Added a fenced, idempotent ledger for logical graph operations. Each extraction or retry reserves a stable operation key, then persists the complete node update before the graph checkpoint advances.
- A crash after ledger completion but before checkpoint recovery reuses the stored update rather than repeating fixture work. A later fencing generation may adopt an unfinished reservation only because the current fixture adapter is deterministic and local.
- This is not an exactly-once guarantee for future external model calls. Provider-backed operations require idempotency support or an explicit unknown-result reconciliation state before reservation adoption is allowed.

## 2026-11-04 — Application completion plan

- Consolidated documentation discovery into `docs/application-completion-plan.md`. Completion is a production-capable sector-neutral runtime and governed Trade Finance proving path, with an extension contract rather than prebuilt schemas for every sector.
- The enforced order is M0 acceptance/CI, reusable elements/parser, packet workflow, calibrated evaluation/model routing, secure review/learning ingestion, then promotion/operations/deployment.

## 2026-11-04 — M0 operational hardening

- Added bounded request correlation, a shallow liveness probe, a dependency-backed readiness probe, and a compatibility health alias for local supervision.
- Added the first CI workflow. It enforces locked dependencies, static compilation, and whitespace checks; acceptance scenarios are added in the next M0 increment.

## 2026-11-04 — M2 registered domain bindings

- Replaced the worker's Bill-of-Lading-specific dispatch with an explicit typed domain-binding registry. Intake, execution-context pins, fixture admission, schema lookup, and harness selection now derive from the same registered binding.
- Added an Insurance Certificate of Insurance synthetic pack and deterministic fixture adapter. It runs through the existing graph contract without a sector-specific graph branch.
- Kept type packs declarative and adapters outside pack directories. Added registry, provider, contract, and adapter files to the graph build digest so resumed work fails closed after executable behavior changes.

## 2026-11-04 — Durable review parking and resume

- Added the M1/M0 review-gate foundation required by the Implementation Blueprint §2.3: a stable review case is prepared idempotently before a pure LangGraph interrupt node. The worker releases its lease on park.
- A decision is immutable and idempotent on `decision_id`; its transaction appends the decision event and queues a resume. The worker resumes with `Command(resume=decision)` on the original `run_id` thread, rather than a fresh graph invocation.
- M1 supports package-level accept-exceptions and reject-package decisions. Field-level corrections, rescan, reviewer claims, and adjudication remain M4 scope.
- Added a local graph-build registry. New executions pin graph version, graph artifact digest, LangGraph version, and state-schema version. A worker quarantines an unavailable build as `BLOCKED_VERSION_SKEW` rather than running a parked thread against changed code.
- Production worker invokes and direct fixture graph invokes now request synchronous LangGraph durability, so a completed graph step is checkpointed before the next step proceeds.

## 2026-11-05 — M2 saved parse structural contract

- Hardened the saved-JSON parser boundary to require artifact and source identifiers, a 64-character hexadecimal source digest, unique positive page numbers, finite positive page dimensions, image-pixel coordinates, and right-angle rotations.
- Required unique element IDs, existing page references, finite page-bounded boxes, and recognized text, signature, and table shapes. Table rows and cells require text, identifiers and page-bounded boxes; duplicate JSON keys and cell IDs are rejected.
- This validates the declared parse structure, not the authenticity of the original document digest, OCR geometry, rendering transforms, or a live parser. The uploaded JSON artifact's own identity remains separate from the source document identity declared inside it.

## 2026-11-05 — M2 domain-configured field attempt budgets

- Added a declarative `retry_policy.json` to each registered type pack, selected through `DomainBinding`. Limits count the initial extraction as attempt 1. Bill of Lading defaults to one total attempt and permits two for `gross_weight_kg`; Insurance defaults to one total attempt and permits no retries.
- Added a typed retry-policy contract and a fail-closed loader for policy version, exact shape, positive integer limits and schema-field overrides. Existing type-snapshot hashing automatically pins the policy files. Intake and direct fixture execution pin the resolved policy in execution context; the worker compares the local policy with that pin before passing it as durable graph input.
- Replaced the single global retry counter with complete replacement maps of per-field attempt counts. Routing chooses the first eligible field in sorted order, skips exhausted fields and advances to existing rules/rollup when no budget remains. Logical retry operation keys and trace numbering use the selected field's next attempt number; the existing durable attempt ledger continues to own replay reuse.
- Kept the existing graph nodes and overwrite-only state semantics. The manifest now reports field attempt counts. Bumped graph/pipeline version to `m2.0` and state-schema version to `3`, passed the current state-schema pin into package submission, and included both intake paths in the executable graph digest. No database migration or runtime provider change is required.
- Applied review corrections within this module: the worker now checks graph-build compatibility before interpreting type/policy pins, so unavailable old builds follow the existing `GraphVersionSkew` quarantine path. Both worker and CLI pass a shared computed `recursion_limit`: twelve base steps plus three for every permitted retry across schema fields. This covers the current longest review/manifest path and graph bookkeeping without depending on LangGraph's environment-dependent default or imposing an unrelated policy cap.
- `uv sync --locked`, `uv run python -m compileall -q src` and `git diff --check` passed. No tests were added or run; fixture execution, database-backed recovery and multi-field runtime acceptance remain unverified in this module.

## 2026-11-05 — M2 declarative element contracts

- Added `element_contract.json` to the Bill of Lading and Insurance packs. Each schema field declares one of `Text`, `Table`, `Presence` or `Derived`, plus explicit `evidence_required` and `retry_eligible` booleans. Existing pack evidence requirements remain enabled; only the Bill of Lading gross-weight derivation is retry eligible.
- Added typed element contracts and a fail-closed registry resolver for exact schema-field coverage, duplicate/unknown declarations, supported kinds, strict boolean flags and contract version/shape. `DomainBinding` exposes both the registered filename and the validated resolved contract.
- API intake and the direct fixture CLI pin the resolved contract in execution context. The worker compares that pin with the local registered contract, passes it into required graph state, and the manifest emits it. Existing snapshot hashing includes the new declarative files.
- The existing verification node now uses the pinned evidence requirement and records disallowed or unknown retry requests as evidence errors, excluding those requests before the existing retry selection. Extraction, retry implementation, budgets, graph nodes and persistence are unchanged.
- Added both declarative contracts and the graph registry itself to the executable graph digest; existing digest inputs already include the domain registry and typed contract files. Bumped graph/pipeline version to `m2.1` and state-schema version to `4` so older parked states fail closed.
- Sources: `docs/application-completion-plan.md` Phase 2; `PLAN.md` Phase 4; Bill of Lading `schema.json` and `SKILL.md` output contract; registered fixture adapters and retry policies. This module declares and enforces element metadata; reusable extraction harnesses, additional parser support and runtime acceptance checks remain later work.
- Validation: `uv sync --locked`, `uv run python -m compileall -q src` and `git diff --check` passed. No tests, database changes or commits were made. Fixture execution and worker/checkpoint recovery remain unverified by this module.

### M2.2 — Declarative fixture extraction

- Replaced the insurance-specific fixture adapter with a shared deterministic fixture harness driven by validated element source mappings. Text mappings may use a regex with exactly one capture group; Presence mappings explicitly map source text to booleans. Unsupported mappings and unmapped values fail closed. Presence fields retain the fixture's pass/exception rule and evidence shape; retries remain disabled for this harness.
- Kept the Bill of Lading adapter unchanged. Updated the provider factory and its callers to supply the registered binding, and pinned the insurance harness version to `declarative-fixture-v1`. Bumped the graph and pipeline version to `m2.2` and included the shared harness in the executable digest; the state schema remains version `4` because its shape did not change. The changed insurance contract changes its type snapshot digest.
- Validation: `uv sync --locked`, `uv run python -m compileall -q src`, and `git diff --check` passed. A direct fixture check matched all three insurance expected values and evidence element IDs, preserved the coverage rule, and confirmed Bill of Lading still selects its specialized harness. This check did not exercise PostgreSQL-backed end-to-end execution.

## 2026-11-05 — M0 real-PostgreSQL acceptance suite

- Added a standard-library `unittest` acceptance suite and a local runner that creates one uniquely named `idp_acceptance_<uuid>` PostgreSQL database, applies all migrations, and retains it after the run for audit. The tests reject all database names that do not have this prefix, including the normal local `idp` database.
- The suite exercises duplicate package intake and conflict detection; concurrent lease acquisition; stale-worker event rejection after a fenced lease takeover; durable attempt-result replay; concurrent review-decision replay with exactly one resume event; and successful/then-fenced LangGraph PostgreSQL checkpoint writes.
- Added a PostgreSQL 17 GitHub Actions job. CI supplies a disposable service database only to the runner; the existing static job now compiles test and script sources too.
- Local validation passed six tests against a retained isolated database. M0 remains open: an actual process-kill/restart worker test and full worker-level park/resume recovery test are still required before its milestone exit can be declared satisfied.

## 2026-11-05 — M0 worker recovery and strict checkpoint serde

- Added two worker-level acceptance cases to the existing isolated PostgreSQL suite. One ends a separate worker process immediately after its final durable graph checkpoint but before terminal package publication; after its one-second test lease expires, a fresh worker completes the existing thread. The other parks the canonical Bill of Lading thread for review, records a decision, and resumes that same `run_id` thread to completion.
- Kept the production lease, outbox-claim, and heartbeat defaults unchanged. The `LocalWorker` constructor now accepts positive explicit durations solely so the crash-recovery test can use short local leases; normal runtime construction continues to use 600-second execution leases, 300-second outbox claims, and a 90-second heartbeat.
- Pinned LangGraph checkpoint serialization to an explicit allow-list of the platform's three durable state enums. The acceptance suite and GitHub Actions now run with `LANGGRAPH_STRICT_MSGPACK=true`, proving the next LangGraph strict-default change will not make current threads unreadable.
- This closes the worker-specific M0 acceptance gap identified by the prior suite. Backup/restore operational documentation and the remaining broader completion-plan phases are still separate work; no production-completeness claim is made here.

## 2026-11-05 — M3 packet foundation

- Added the first sector-neutral packet persistence boundary: packet runs, packet-document membership, append-only packet events, and an immutable packet manifest digest. A document retains its independent run and status; linking it to a packet does not replace its provenance or outcome.
- Added a declarative Trade Finance Letter of Credit packet manifest. It names the five required documents (bill of lading, certificate of origin, commercial invoice, insurance document, and packing list) and four future cross-document comparison declarations, each with its dependencies and version. The runtime validates the manifest's exact shape and identity and pins its raw-byte digest.
- Completeness evaluation explicitly reports missing document types and marks the packet `INCOMPLETE` until every attached required document is completed. It records comparison-rule IDs as deferred; this foundation cannot create a discrepancy, rejection, or compliance decision. Document status is derived from the linked package run, never supplied by a caller.
- Validation: the strict MessagePack M0 suite plus an M3 real-PostgreSQL partial-packet scenario passed nine tests. Classification, segmentation, extracting the other four Trade Finance document types, and executing versioned set comparisons remain the next M3 increments.

## 2026-11-05 — Phase 1 governance and local backup safeguards

- Updated `docs/git-workflow.md` to make Git mutations approval-only: implementation and test requests do not authorize commits, pushes, merges, rebases, cherry-picks, branch/worktree changes, or remote changes. Work is left as a reviewable local diff unless the user explicitly approves a specific operation.
- Updated `docs/model-reasoning-allocation.md`: GPT-6.1 Sol with very high effort handles architecture and core contract decisions; GPT-6.1 Terra with high effort implements established designs, including safety-sensitive implementation; GPT-6 Luna with low effort is reserved for bounded leaf changes. Cross-cutting or uncertain work escalates to Sol.
- Added `docs/local-backup-restore.md` and `scripts/local_backup.py` for local PostgreSQL custom-format dumps and filesystem artifact copies, SHA-256 inventory verification, `pg_restore --list` validation, and restore into a fresh `idp_restore_` database plus a new artifact root outside the repository. The restore helper rejects unapproved target names, the configured source database, non-empty database/artifact targets, unsafe backup symlinks, and artifact roots inside the repository; it does not use `pg_restore --clean`.
- Added `tests/test_local_backup.py`. The final focused suite passed 14 tests, covering checksum/inventory tampering and restore-target guards; compileall and `git diff --check` also passed. The phase-1 safeguards were committed locally as `c4bbdb0`; the commit was not pushed. No live user-data backup or restore was performed, and database recovery behavior has not been exercised against a real restore target. No fixtures or evaluation assets were changed.

## 2026-11-05 — M3 immutable document stage records

- Added migration 008 after the packet foundation. Logical packet documents may exist before extraction; their source artifact, original source page numbers, and registration provenance are immutable. Classification and segmentation results have separate explicit known/unknown/ambiguous/failed/incomplete dispositions, immutable snapshots, provider provenance, per-document idempotency, and append-only history enforced in PostgreSQL.
- The boundary captures stage observations; it does not execute classification or segmentation. One logical document has one original page selection; known segmentation must resolve that exact selection. Existing attachments retain their source reference and provenance without inventing page references or successful stages. A future splitter must register each logical document and its original source pages.
- Packet/document HTTP endpoints now expose intake, immutable stage history, one-time matching extraction links, events, and refreshed completeness. Document status comes from the latest stages and durable extraction completion event, including acceptance state. Rejected, missing-result, failed, unknown, ambiguous, incomplete, and still-processing results cannot become accepted documents or ready packets. Packet comparisons and packet acceptance remain deferred.
- Verification: the strict MessagePack real-PostgreSQL suite passed 19 tests, including an existing-data 007→008 migration, concurrent stage replay, conflicting retries, source/page/type mismatches, direct SQL mutation rejection, uncertain-stage permutations, durable result refresh, rejected/absent completion results, and the FastAPI flow. The 14 local-backup tests, compileall, and diff whitespace check passed. No golden fixtures, eval assets, commits, pushes, merges, or deletions were performed.

- Review corrections: document rollup now evaluates classification, segmentation, and package results in that order so a downstream failure cannot mask an upstream unresolved stage. Acceptance coverage exercises all 144 combinations of absent/known/unknown/ambiguous/failed/incomplete stages and pending/failed/version-blocked/completed packages. Original and resolved page inputs are strictly bounded to 1–2147483647 at both API and repository boundaries; invalid HTTP requests return 422 before writes, and the maximum valid page round-trips through PostgreSQL.
- Migration review correction: migration 008 now invalidates persisted ready/review/completed states for packets with legacy attachments lacking stage evidence and appends `PACKET_READINESS_INVALIDATED` in the same transaction. The existing-data upgrade test seeds a ready packet containing all five completed required documents, inspects stored `INCOMPLETE` directly immediately after migration, and verifies existing events are unchanged and migration replay adds no duplicate event.

## 2026-11-05 — M2.6 bounded Free Text and Handwriting

- Added reusable, deterministic `FreeText` and `Handwriting` executors. Free Text accepts only declared `text_block` source IDs, retains configured ordering and one evidence record per span, and fails closed for missing, duplicate, wrong-kind, or over-bound inputs.
- Added canonical `handwriting_region` validation: each region has unique, ordered, page-bounded lines with a parser text candidate and finite confidence. The executor emits the raw candidate only at or above the immutable cell threshold; otherwise it records a line-level abstention with its evidence. It does not repair handwriting or make authenticity, legal-validity, or document-decision claims.
- Extended declarative contracts for `FreeText` plural source mappings and `Handwriting` singular source mappings without changing custom Bill of Lading mappings. The Certificate of Insurance lane now proves both through the existing registered worker/harness path, with strict type-cell configuration validation and no live model path.
- Validation: `uv run python -m compileall -q src tests`, `git diff --check`, and 34 focused unit tests passed. The strict MessagePack real-PostgreSQL suite passed all 20 acceptance tests, including crash recovery and the Certificate of Insurance shared-worker path. The expected tampered-cell acceptance test logs its intentional `UnsupportedInput` failure and passes.

## 2026-11-05 — M4 governed candidate foundation

- Added migration 009 and immutable `DRAFT` learning-candidate snapshots. A candidate records its source evidence, proposal digest, provenance, and package audit event, but has no lifecycle transition or runtime serving path.
- Candidate eligibility is evaluated from stored append-only evidence: only GOLD correction/adjudication events with explicit candidate-generation permission, matching element kind, and valid training consent qualify. Type×element candidates are bound to the evidence package's persisted document type; platform-element candidates require platform consent and cannot name a document type.
- Added tenant-scoped draft create/list APIs. No API can modify active skills, cells, prompts, routes, models, or runtime decisions. Evaluation, approval, release, and rollback remain later governed milestones.
- Validation: compile, whitespace diff check, and 22 strict real-PostgreSQL acceptance tests passed, including repository and HTTP tests for source-type binding, cross-type denial, replay, append-only storage, and tenant isolation.

## 2026-11-05 — M3 Commercial Invoice lane

- Added a versioned Trade Finance Commercial Invoice v1 pack using the shared deterministic declarative harness. The fixture extracts labeled invoice number, beneficiary, currency, canonical decimal total, and UN/LOCODE port fields with region evidence.
- The pack has no invoice-specific runtime code and does not execute cross-document amount or port decisions; those remain the later Letter-of-Credit packet comparison module.
- Validation: focused fixture test and 23 strict real-PostgreSQL acceptance tests passed, including worker/checkpoint execution of the registered invoice fixture.

## 2026-11-05 — M3 Packing List lane

- Added a versioned Packing List fixture lane with reusable Table and Derived executors. Gross weight is a canonical decimal derived only from goods-row evidence; the displayed total is retained separately and is not used as a source value.
- Validation: focused fixture validation and 24 strict real-PostgreSQL acceptance tests passed, including worker/checkpoint execution. The worker test caught and corrected the required table-column schema metadata.

## 2026-11-05 — M3 Insurance Document lane

- Added a distinct `trade_finance/insurance_document/v1` fixture lane rather
  than reusing the generic Certificate of Insurance element-fixture pack. The
  registered deterministic harness extracts only labelled policy reference,
  insurer, insured party, currency, stated sum insured, and stated percentage
  basis, each with original region evidence.
- The lane makes no claim about policy authenticity, legal validity, insured
  party equivalence, or adequacy against the credit. Those are deliberately
  deferred to the bounded, evidence-linked Letter-of-Credit packet comparison
  after every required document has completed.
- Validation: focused fixture test, compileall, whitespace diff check, and all
  25 strict MessagePack real-PostgreSQL acceptance tests passed, including the
  registered Insurance Document worker/checkpoint path.

## 2026-11-05 — M3 Certificate of Origin lane

- Added a versioned Trade Finance Certificate of Origin v1 fixture pack. It
  pins platform Text, CheckboxMarks, and Presence mechanics to distinct
  type-by-element cells and preserves the actual parser mark/stamp regions.
- The lane extracts no legal conclusion. Ambiguous marks remain explicit, and
  any beneficiary-name variance is deferred to the evidence-linked
  Letter-of-Credit packet comparison and reviewer queue.
- Validation: the focused cross-lane suite, compileall, whitespace diff check,
  and all 26 strict MessagePack real-PostgreSQL acceptance tests passed,
  including the registered Certificate of Origin worker/checkpoint path.

## 2026-11-05 — M3 Letter-of-Credit packet comparisons

- Added migration 010 for append-only packet comparison results and
  evidence-linked review findings. A comparison verifies every completed
  manifest against the persisted SHA-256 event pin, requires all five required
  document types, and rejects missing, duplicate, malformed, or ungrounded
  comparison inputs before persisting a conclusion.
- The deterministic Trade Finance evaluator covers declared port, gross-weight,
  beneficiary-name, and insurance-coverage comparisons. Variances make only an
  `OPEN` review candidate and packet `REVIEW_REQUIRED`; no comparison can
  accept or reject a presentation.
- Validation: focused comparison tests, compileall, whitespace diff check, and
  all 27 strict MessagePack real-PostgreSQL acceptance tests passed. The
  packet acceptance builds all five completed staged documents, verifies a
  beneficiary variance preserves both source-region records, and proves an
  idempotent replay creates no second finding.

## 2026-11-05 — Sandboxed Docling parser boundary

- Added a local Docling dependency and an isolated subprocess parser for
  sniffed PDF, PNG, JPEG, and TIFF inputs. The boundary verifies the source
  digest, constrains source/output bytes, pages, CPU/address-space where the
  platform allows it, and wall-clock time; it validates canonical output and
  source provenance before the graph sees it.
- Exact saved fixture hashes remain on the deterministic canonical-JSON path.
  Other supported binary sources route through the sandbox and fail closed as
  `UnsupportedInput` on parser errors, timeout, mismatched MIME, malformed
  output, or provenance mismatch. The conservative Docling adapter emits a
  text-only canonical representation; type-specific extraction still fails
  closed when its declared evidence is absent.
- Validation: 16 parser/element tests, compileall, whitespace diff check, and
  27 strict MessagePack real-PostgreSQL acceptance tests passed.

## 2026-11-06 — M5 playground, memory, promotion, canary, operations

- M5.1 playground shell and read APIs (strict CSP, sessionStorage token, textContent rendering, digest-verified sandboxed artifact serving). M5.2 HITL reason codes and bounded image annotations (append-only, source-hash bound). M5.3 per-run context, tenant-scoped append-only pattern snapshots, inert DRAFT proposals gated on signed consent/permission claims.
- M5.4 migration 016 and `release_repository`/`api/promotion`: immutable release pins; held-out dataset must not overlap training; evaluation outcome is judged server-side from stored evaluation runs (critical escape fails, unsealed suite or missing calibration is inconclusive); approval by a different admin binds a snapshot digest recomputed before every serving step; learning freeze blocks approval and serving; rollback and demotion are always allowed.
- M5.5 migration 017: deterministic append-only shadow (never authoritative) and bounded canary (<=25%) decisions; tripwire events demote live releases irreversibly; a pin mismatch discovered while routing trips INVALID_PIN automatically.
- M5.6 migration 018 and `observability`, `ops_repository`, `api/ops`: JSON logs with request/run correlation and hashed tenant, bounded-label metrics, hash-chained governance audit export (+ `idp audit-export --verify`), append-only retention policy records with report-only eligibility, read-only recovery report, Dockerfile/Compose/Prometheus files (not smoke-tested).
- M0 restore drill: `scripts/local_backup.py` backup, verify and restore ran with PostgreSQL 17 tools into a disposable `idp_restore_` database and a new artifact directory; 34/34 public tables and the artifact SHA-256 matched.
- M3: `runtime/packet_stages.py` deterministic marker classifier and splitter with fail-closed stage records; 5 unit tests.
- M2 second sector: insurance and all four-plus trade-finance types complete through the worker end to end in the acceptance suite (playground runs use insurance; durability tests use trade finance).
- Validation: 36 acceptance tests on a fresh database, 23 focused tests, 5 classifier tests.

- Phase A: reuse-safe tests, Windows-safe backup tests, persisted canonical parse artifact, M2 second-sector gate test.

- Phase B: calibration reports + route verification, stratified held-out gate, cost metric, omission/fabrication, scorecard proposal.

- Phase C: sandboxed PDF page render endpoint + multi-page PDF review pane, queue reason chips (single aggregate query).

- Phase D: sample-pack runner + report, intake media gate, documentary_credit classifier type, learning-loop E2E test.

## 2026-11-06 — Post-push verification (codex/m5-playground → origin)

- Pushed tip `c492163` (`docs/trade-finance-sample-report.json|.md` + STATUS Phase D update). Branch tracks `origin/codex/m5-playground`.
- **Tests (runtime):** `uv run python scripts/run_m0_acceptance.py` → **44** tests OK (~85s), fresh `idp_acceptance_*` DB. Focused + OIDC/Compose + backup: `uv run python -m unittest -q tests.test_auth … tests.test_local_backup` → **55** OK, **5** skipped (Windows symlink/permission skips only).
- **Drive zip sample-pack:** extracted to `%TEMP%\idp_tf_unpack` (436 files). Content-free metrics in-repo; `0` auto-accepted; archive is strategy/UI material, not lane-aligned trade-finance documents. See `docs/trade-finance-sample-report.md`.
- **Still on you:** open and merge PR `main` ← `codex/m5-playground` (no open PR detected from this environment without GitHub auth). Compare: https://github.com/asitsahoous/idp-platform/compare/main...codex/m5-playground
- **Optional / not rerun here:** `scripts/ui_smoke.py` against live uvicorn (headless browser); remains a manual gate if you want end-to-end UI proof beyond acceptance tests.

## 2026-11-06 — Complexity-aware model routing (design/ADR)

- Added [`docs/model-routing-complexity.md`](docs/model-routing-complexity.md) as a design-only ADR specifying layered, complexity- and cost-aware model routing without changing runtime code, migrations, or element manifests.
- Framed routing as an optimization (never a source of acceptance authority) across five layered decision points: (a) intake coarse prior, (b) parse/OCR tier selection and scan-quality signal emission at `ParserGateway` (key cost lever for the scanned image PDFs in the Coforge Trade Finance corpus), (c) deterministic-first marker classification escalating only on thin margin, (d) document-type harness acting as starting-tier and budget allocator rather than executor, and (e) element-level selection and one-tier escalation constrained by `allowed_model_profiles`, `RetryPolicy`, `_verify_evidence`, and remaining budget.
- Separated the three governing forces: policy flows down (budget and allow-lists), evidence flows up (bounded escalation on low confidence or verification failure), and the terminal trust gate (`route_with_calibration` in `src/idp_platform/evaluation/routing.py`) remains orthogonal and supreme for authority.
- Defined the pure per-stage contract `route(unit, signals, type_prior, remaining_budget) -> model_profile` with append-only decision recording modeled on `017_routing_decisions.sql`.

## 2026-11-07 — Complexity-aware routing Phase B (selector + routing_profile)

- Added a versioned type-level `routing_profile` pin: `DomainBinding.routing_profile_filename` (default `routing_profile.json`) and `resolve_routing_profile(binding)`. Registered packs default to baseline Tier 0 / zero document budget so existing fixture behavior is unchanged.
- Implemented the pure selector `route(unit, signals, type_prior, remaining_budget) -> RouteSelection` in `src/idp_platform/evaluation/routing.py` alongside the trust gate. Empty signals or zero remaining budget select Tier 0; Derived / `deterministic-only` stays deterministic; the type prior is clipped to `allowed_model_profiles`.
- The selector is not wired into the harness, worker, or pipeline. It never calls `route_with_calibration` and does not grant acceptance authority. No migrations or runtime extraction changes.
- Tests: `uv run python -m unittest tests.test_complexity_routing tests.test_evaluation_scoring tests.test_calibration_and_cost`.

## 2026-11-07 — Complexity-aware routing Phase C and D (wired allocator, escalation, per-tier calibration)

- Wired `route()` into `RoutedDomainHarness` (`src/idp_platform/providers/domain_harness.py`) as the document-type allocator (initializing starting tier and per-document cost budget from `routing_profile` and parse scan signals) and into element `extract` / `retry` (`src/idp_platform/runtime/pipeline.py`), passing the selected `model_profile` into `ModelRequest.model_profile`.
- Added one-tier escalation in `route()` (`src/idp_platform/evaluation/routing.py`) on verification failure (`_verify_evidence` / domain verify errors), sub-threshold confidence against per-field consequence classes (`high: 0.98`, `medium: 0.95`, `low: 0.90`), or retry attempts while `remaining_budget` and `allowed_model_profiles` allow; hitting budget, attempt, or allow-list ceilings halts escalation and routes to `REVIEW_REQUIRED` (`AcceptanceState.PENDING_REVIEW`) rather than an unauthorized model.
- Enforced `Derived` / `deterministic-only` invariance across retries: deterministic units never escalate to a model tier even when type priors are elevated or retries occur.
- Extended `build_calibration_report`, `verify_calibration` (`src/idp_platform/evaluation/calibration.py`), and `route_with_calibration` (`src/idp_platform/evaluation/routing.py`) with optional per-tier `model_profile` binding and `min_confidence` enforcement so every model-backed stage terminates at the trust gate and cheaper or uncalibrated tiers cannot auto-accept.
- Persisted append-only per-element routing decisions on `PipelineState.routing_decisions`, attempt records, and output manifests without introducing a new SQL migration. Existing registered fixtures stay at default Tier 0 / budget 0 with unchanged behavior.
- Tests: `uv run python -m unittest tests.test_complexity_routing tests.test_evaluation_scoring tests.test_calibration_and_cost tests.test_element_harness_registry tests.test_table_derived_executors tests.test_commercial_invoice_fixture tests.test_packing_list_fixture tests.test_insurance_document_fixture tests.test_certificate_of_origin_fixture tests.test_free_text_handwriting_executors tests.test_checkbox_presence_executors tests.test_document_types`.

## 2026-11-07 — Review findings remediation (routing, parser boundary, samples, fail-closed calibration)

- Updated `LocalWorker._execute_graph` (`src/idp_platform/runtime/worker.py`) to dispatch `SavedParseArtifactParser` for any canonical parse JSON upload (`application/json`, `application/vnd.idp.parse+json`) in addition to exact fixture SHA-256 matches, reserving `DoclingSandboxParser` and `PARSE_ARTIFACT_RECORDED` persistence for binary PDF/image sources.
- Aligned `gen_bill_of_lading` in `scripts/generate_trade_finance_samples.py` with `BillOfLadingFixtureHarness` (`doc_e01`–`doc_e12` element IDs, 6-column goods table with `TOTAL` row) and regenerated `samples/trade_finance/` (`--count 40 --seed 1`).
- Hardened `DeclarativeFixtureHarness`, `BillOfLadingFixtureHarness`, and `PackingListFixtureHarness` so missing source element IDs return `normalized_value: None` with `null_reason: "missing_source_element"` and an exception rule (routing to `PENDING_REVIEW`) rather than raising `KeyError`. `DeclarativeFixtureHarness.apply_rules` also emits an exception rule when `CheckboxMarks` state is `ambiguous`, `obscured`, or `None`.
- Made `RoutedDomainHarness` resilient when `delegate.extract` or `delegate.retry` raises before model routing, added `restore_state` to rehydrate routing state from `PipelineState` across fresh worker harness instances, and updated `pipeline.py` `retry` to merge `routing_decisions` by `(field_id, attempt)` rather than overwriting prior attempts.
- Pinned `routing_profile` on `ExecutionContext` (`src/idp_platform/contracts/base.py`, `src/idp_platform/api/app.py`, `src/idp_platform/cli.py`), verified it in `worker.py` and `pipeline.py`, and exposed a compact summary in `playground_repository.summarize_pins`.
- Fixed `verify_calibration` (`src/idp_platform/evaluation/calibration.py`) to fail closed with `calibration_profile_mismatch` when `model_profile` is requested by the caller but missing or mismatched on the report, and removed the duplicate condition.
- Passed `OllamaModelGateway` into `create_domain_harness` from `LocalWorker` when `settings.model_provider == "ollama"`, and populated `ModelRequest.input` with `source_text` and `source_elements` extracted from the parse artifact.
- Scoped trust-gate exception `rule_id` to `calibration_trust_gate:{field_id}`, moved scan-quality Tier 0→1 bump into `route()`, changed `scripts/scaffold_document_type.py` cell stub `guidance` to `list[str]`, and added `packing_list.py` and `calibration.py` to `graph_registry.py` digest inputs.
- Leftover (intentionally skipped per scope): `DOCUMENT_TYPE` SQL check-constraint migration and live browser `scripts/ui_smoke.py`.

## 2026-11-07 — Automatic intake API + playground default

- `POST /v1/intake` with `route_automatic_intake` (marker classify → executable binding).
- Agent aliases `GET /v1/runs/{id}` and `/events`.
- Playground default upload uses `/v1/intake`; fixture override checkbox for `/v1/packages`.
- Acceptance: `test_automatic_intake_classifies_and_queues_without_type_form` (45 tests total).

## 2026-11-07 — Continual learning + Studio shell increment

- Migrations `020_learning_candidate_document_type.sql` and `021_improvement_ledger.sql`.
- `ImprovementLedger` records candidate drafts, release create/approve, and tripwires; exported via `audit_export`.
- Playground rebranded to Iron Mountain IDP Studio; routing decisions, WAITING_REVIEW resume, improvement ledger tab.
- `DOCUMENT_TYPE` candidate path in API/repository with `element_kind=taxonomy`.

## 2026-11-07 — Routing profile JSON-canonical pin check (acceptance green)

- Root cause: `extract` compared pinned `routing_profile` from JSONB (`[]` for empty
  `field_consequence_class`) to `asdict(RoutingProfile)` (`()`), failing closed even
  when pins matched logically. The worker already JSON-normalized; the graph did not.
- Added `canonical_routing_profile_dict` in `evaluation/routing.py`; wired
  `pipeline.py` `extract` and consolidated `worker.py` pin verification.
- Regression: `tests/test_complexity_routing.py::test_canonical_routing_profile_dict_matches_jsonb_pins`.
- Validation: `uv run python scripts/run_m0_acceptance.py` → 44 tests OK on Cloud Agent
  (PostgreSQL 16, `IDP_ACCEPTANCE_MAINTENANCE_URL=postgresql:///postgres`).

## 2026-11-07 — Ollama tier tags + Compose validation checkpoint

- `resolve_ollama_model_tag` maps `local-ollama-structured-v1` / `local-ollama-vision-v1`
  to `IDP_OLLAMA_STRUCTURED_MODEL` / `IDP_OLLAMA_VISION_MODEL` (fallback: `IDP_OLLAMA_MODEL`).
- `scripts/validate_compose_stack.py` asserts stack files/services; CI `static` job runs it
  (renders `docker compose config` when Docker is present).
- Docs: `docs/2026-11-07-idp-completion-checkpoint.md`; `PLAN.md` Phase 8 status reconciled.
- Validation: `scripts/run_m0_acceptance.py` → **46/46 OK** (includes `test_ollama_model_gateway`).

## 2026-11-07 — Worker classify/split on parse artifact

- `worker_intake_stages.record_worker_intake_stages` runs before graph extraction; mixed
  invoice/packing parse artifacts park with `WAITING_REVIEW` / `classify_split`.
- Playground stage bar falls back to worker execution events when no packet stage records exist.
- Acceptance: `test_worker_intake_classify_split_parks_mixed_parse_artifact`.

## 2026-11-07 — Mixed parse segment fan-out

- `segment_fanout.queue_segment_fanout` submits child package runs with page-sliced parse artifacts.
- Parent run completes with `acceptance_state: SEGMENT_FAN_OUT` and `child_run_ids`.
- Acceptance: `test_worker_fanout_routes_mixed_parse_segments_separately`.

## 2026-11-07 — LC packet assembly for segment fan-out

- `register_fanout_packet` opens `trade_finance/letter_of_credit/v1` and attaches each child run.
- Parent manifest and fan-out event carry `packet_id`; example corpus manifest added.
- `.gitignore` includes `local-corpus/`.

## 2026-11-07 — Corpus verification and Compose smoke script

- `samples/trade_finance/tf_mixed_invoice_packing.json` for LC segment proving.
- `scripts/verify_trade_finance_corpus.py` validates manifest samples + mixed split (CI static).
- `scripts/compose_up_smoke.sh` brings up Compose and probes `/readyz` when Docker is present.

## 2026-11-07 — Implementation closure (docs + CI taxonomy)

- `docs/2026-11-07-implementation-closure.md` reconciles IDP/M5/Studio plans with `main`.
- Docs/handoff: acceptance count **48**; PRs through #15; `verify_taxonomy_markers.py` in GitHub `static` CI.

## 2026-11-07 — Studio Registry explorer + quick-run + dev token

- Registry tab: full taxonomy (69 types), harness skill summaries, allowed model profiles by element, tier catalog.
- Quick test samples on Process; `POST /v1/playground/quick-run`; `POST /v1/playground/dev-token` in test mode; run workspace Timeline/Config/API views.

## 2026-11-07 — Iron Mountain Studio UX + taxonomy gate

- Process home: Recent runs / Needs attention columns; intake fan-out banner; detected-document segment cards on run workspace.
- Playground API: `detected_segments` and `segment_fanout` on run detail from manifest/events.
- CI static: `scripts/verify_taxonomy_markers.py` (69 Trade Finance taxonomy profiles, 6 modeled extraction).

## 2026-11-07 — Remaining code-review follow-ups (intake API + tests + compose smoke)

- `/v1/intake` declares `execution_plan: segment_fanout`, `anticipated_acceptance_state`, and `proposed_segments` when mixed parse artifacts will fan out at the worker.
- `scripts/compose_up_smoke.sh` tears down with `docker compose down` by default; set `IDP_COMPOSE_SMOKE_DESTROY_VOLUMES=1` to remove volumes.
- Unit tests: `test_register_fanout_packet`, mixed intake routing; acceptance: `test_automatic_intake_mixed_parse_declares_segment_fanout`.

## 2026-11-07 — Code review hardening (fan-out + verify scripts)

- Fan-out worker resumes from existing `INTAKE_SEGMENT_FANOUT` without duplicating events.
- `latest_event_payload` on execution repository; segment slices carry `parent_source_sha256` + body-bound `source_sha256`.
- `verify_build_complete.py --full` validates DB env before static gates; corpus checks manifest `source_sha256` pins.

## 2026-11-07 — Build complete verification entrypoint

- `docs/BUILD_COMPLETE.md` records integration SHA, merge list, and gate commands.
- `scripts/verify_build_complete.py` runs static gates; `--full` adds `run_m0_acceptance.py`.
- `STATUS.md` *Current integration* block marks roadmap closed on `main`.

## 2026-12-08 — V4.2 Confidence Engine signals, certification, and P0-04A split gates

- Added `src/idp_platform/evaluation/confidence_signals.py` (`Candidate` SHA-256 digest binding, `token_signals`, `verify_quote`, `agreement`, `field_correct`, `class_correct`, `attach_score`, `score_matches`).
- Added `src/idp_platform/evaluation/confidence_engine.py` (`LogisticEstimator`, monotone `ScalarCalibrator` for `identity`/`platt`/`beta`/`isotonic`, exact `clopper_pearson_upper`, `choose_threshold`, `evaluate_policy`, `Certificate`, fail-closed `certify_decision`).
- Added `src/idp_platform/evaluation/score_artifact.py` (`idp.score-artifact/1` JSON export and `SHADOW_ONLY` out-of-band digest-verified scoring).
- Fixed null-retry confidence overwrite bug in `src/idp_platform/providers/domain_harness.py` so falling back to attempt 1's value preserves attempt 1's confidence.
- Added `evaluate_packet_split_gates` (`P0-04A` hard packet zero-gates) in `src/idp_platform/runtime/packet_stages.py`.
- Added unit tests in `tests/test_confidence_engine.py` and documentation in `docs/confidence-engine.md` and `docs/evaluation-scorecard.md`.


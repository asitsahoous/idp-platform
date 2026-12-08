# Project status

## Current integration — Drive UX + E2E (2026-11-10)

- **Branch:** `main` through PR [#38](https://github.com/asitsahoous/idp-platform/pull/38) (journey QA); Studio UX [#30](https://github.com/asitsahoous/idp-platform/pull/30)–[#33](https://github.com/asitsahoous/idp-platform/pull/33); intake/parser [#36](https://github.com/asitsahoous/idp-platform/pull/36)–[#37](https://github.com/asitsahoous/idp-platform/pull/37)
- **GitHub CI:** green (`static` + **49/49** `m0-acceptance`)
- **Status snapshot (archived):** [`docs/archive/platform-status-2026-11-10.md`](docs/archive/platform-status-2026-11-10.md)
- **Current docs index:** [`docs/README.md`](docs/README.md)
- **E2E:** [`docs/e2e-verification.md`](docs/e2e-verification.md) · `scripts/journey_qa.py` · `scripts/ui_smoke.py`
- **Drive sync manifest:** [`docs/github-engineering-sync-manifest.md`](docs/github-engineering-sync-manifest.md)

## Prior integration — build complete (2026-11-07)

- **Branch:** `main` through PR [#14](https://github.com/asitsahoous/idp-platform/pull/14) (Registry explorer, quick-run, dev token mint); [#13](https://github.com/asitsahoous/idp-platform/pull/13) Studio home/segments/taxonomy gate
- **GitHub CI:** green on `main` (`static` + taxonomy/corpus + `m0-acceptance`, **48** acceptance tests)
- **Closure doc (archived):** [`docs/archive/2026-11-07-implementation-closure.md`](docs/archive/2026-11-07-implementation-closure.md)
- **Verify locally:** `uv run python scripts/verify_build_complete.py --full` (see `docs/BUILD_COMPLETE.md`)
- **Align clone:** `./scripts/align-local-with-github.sh`

Historical milestone notes below are not the current baseline.

## Iron Mountain Studio checkpoint — 2026-11-07

- The next product increment is specified in
  `docs/iron-mountain-studio-build-plan.md`. It replaces normal-flow manual
  sector/document-type selection with automatic safe intake: parse,
  classify, split, per-segment pinned route, extract, and review when
  uncertain.
- Authenticated UX reference review covered Reducto Studio and Unsiloed
  Playground. The plan adopts upload-first flow, composable stages,
  source/result/API views, and task-oriented configuration—but does not copy
  their assets, screenshots, code, or mutable production-configuration model.
- **Release-health (2026-11-07):** `routing_profile` pin check in the
  graph `extract` node now uses JSON-canonical comparison (`[]` vs `()` after
  JSONB round-trip). Local `scripts/run_m0_acceptance.py` → **48/48 OK**.
  Studio expansion can proceed after merge and green GitHub CI.

## IDP completion progress — 2026-11-07 (`cursor/idp-completion-ebaf`)

- Merged to `main`: routing_profile JSON-canonical pin fix ([#3](https://github.com/asitsahoous/idp-platform/pull/3)); **44/44 acceptance OK** on branch CI.
- Continual learning: migration `020` adds `DOCUMENT_TYPE` learning candidates; migration `021` + `ImprovementLedger` (audit export includes ledger rows).
- Playground / Studio shell: **Iron Mountain IDP Studio** title, **Process** tab, advanced upload disclosure, routing decisions on run detail, package-level **resume** control, **Ledger** tab (admin).
- **Automatic intake:** `POST /v1/intake` classifies parse artifacts (and PDF/images via Docling when available) and routes without form fields; playground default upload uses it (fixture override in advanced drawer).
- Studio UI: Iron Mountain nav (Process · Packets · Review · Evaluate · Govern · Developer · Ledger), three-pane run workspace, intake/split timeline on run detail, Developer API patterns.
- Ollama routing tiers map via `IDP_OLLAMA_STRUCTURED_MODEL` / `IDP_OLLAMA_VISION_MODEL`; `scripts/validate_compose_stack.py` checks Compose definitions.
- Worker records classify/split on parse artifacts; eligible multi-segment uploads fan out via `INTAKE_SEGMENT_FANOUT` to child runs per type.
- Segment fan-out registers an LC `packet_runs` row and attaches each child run with page bounds.
- Corpus gate: `scripts/verify_trade_finance_corpus.py` over `samples/trade_finance/` (40 + mixed) in CI `static`.
- Operations: `scripts/compose_up_smoke.sh` for Docker hosts; PDFs stay in `local-corpus/` (gitignored).

## M5 / playground acceptance — 2026-11-07 (merged via PR #3)

- Fixes graph/worker alignment on pinned `routing_profile` dicts after
  PostgreSQL JSONB serialization (empty `field_consequence_class` list vs tuple).
- Full strict PostgreSQL acceptance suite verified on this VM (Postgres 16).
- Remaining product gaps: Iron Mountain Studio shell, continual-learning ledger
  and `DOCUMENT_TYPE` SQL migration, Compose/OIDC drills (see completion plan).

## M5 checkpoint — 2026-11-06 (branch `codex/m5-playground`, local commits only, not pushed)

- M5.1–M5.6 are implemented and verified locally: playground (upload, pins, artifacts, evidence), HITL review with bounded image annotations, append-only pattern memory with inert proposals, governed release snapshots (held-out gate, server-side evaluation judgement, separate approver, learning freeze, lifecycle graph), shadow/canary decisions with tripwire demotion, and operations (JSON logs, `/metrics`, hash-chained audit export, retention policy records, recovery report, Compose stack).
- M3 classifier/splitter execution: deterministic local marker rules in `runtime/packet_stages.py`; fail-closed, advisory stage records only (unit-tested; HTTP trigger added later, see below).
- M0 restore drill performed 2026-11-06 against disposable `idp_drill_*`/`idp_restore_*` databases and a new artifact directory; table inventory and artifact SHA-256 matched. See `BUILD_LOG.md`.
- Verification: 36 PostgreSQL acceptance tests (fresh `idp_acceptance_*` database each run — a reused database fails older tests that assume a clean state) and the 23-test focused suite pass. `tests/test_local_backup.py` has 5 Windows-only failures (symlink/permission semantics) unrelated to this work.
- Not verified: Docker Compose (Docker unavailable on this machine); real OIDC/JWKS against an external IdP; automatic `INVALID_PIN` tripwire path needs a tampered-pin fixture that append-only triggers prevent creating.
- Drive-derived playground UI pass (`playground-ui-gaps.md`, 15 items), applied 2026-11-06:
  - Applied: 1 stage bar (server-derived; unrecorded stages read "not executed"), 3 field cards with confidence (null shown as null), state chips and numbered markers, 5 correction flow (reason revealed after an edit, Record disabled until confirmed or UNSURE, machine-proposed value kept visible), 6 decision receipt and per-field history without a screen wipe, 7 queue KPI tiles (computed client-side from the run list; elapsed wait only, no SLA), 9 upload card (selects from `/v1/playground/contract`, drop zone, accepted types/size, tier note), 10 packet findings side by side as "review candidate", 11 conflict view (read-only; resolution stays an append-only admin adjudication), 12 evaluation scorecards (no combined score), 13 read-only candidate/promotion gate views with explicit NOT_CONFIGURED/"not reported" states, 14 pins table with "unpinnable" flags, 15 palette.
  - Applied with limits: 2 two-pane workspace with page navigation and drawing on the viewed page — only image sources are displayed, so PDF pages are not rendered (needs a renderer/pdf.js, which the strict CSP and no-new-dependency stance defer). 4 evidence-less fields are shown as "missing evidence" exceptions, but cannot be registered as reviewable occurrences because occurrences require at least one evidence region (database constraint). 8 reason chips and per-run distribution appear on field cards and the run page; chips on queue rows are deferred because no existing list endpoint exposes per-run reasons (would need an N+1 or a new aggregate query). 12 renders every reported metric as its own tile; the repo defines no fixed "four scores" schema, so confirm which four are canonical.
  - Deferred by design (from the "do not copy" list): auto-accepted chips, one-click promote/rollback, model-swap config edits, credits/keys/billing, MCP/curl snippets.
  - Verification caveat: the UI was loaded in headless Edge against stubbed API data (no script errors, key sections rendered) but has not been exercised against a live server in a browser session.
- M3 classifier/splitter now has a governed trigger: `POST /v1/playground/packets/{packet_id}/documents/{packet_document_id}/stage-execution` (reviewer/admin JWT, tenant-scoped). It runs only on a digest-verified canonical parse artifact (otherwise 409), validates candidates against registered types, appends deterministic idempotent advisory stage records, only proposes splits, and reports `acceptance_effect: none`. Binary sources parsed by the sandbox are not stored as a canonical parse artifact, so they are refused until that artifact is persisted.
- The pasted GitHub PAT in the original chat must be revoked by the user. Push and merge need explicit approval.

## Current state — 2026-11-05

- M0 worker durability acceptance and the M3 packet persistence foundation are implemented in this worktree; see `BUILD_LOG.md` for scope and remaining milestone boundaries.
- Local M3 checkpoint: immutable classification and segmentation stage records and the packet/document-stage API are implemented and locally verified with 19 passing PostgreSQL acceptance tests. This module is not committed or pushed yet. The next M3 implementation scope is actual classifier/splitter execution or additional document lanes.
- Phase 1 governance closure is documented: Git mutations require explicit, operation-specific user approval, and model routing follows the Sol/Terra/Luna policy in `docs/model-reasoning-allocation.md`.
- Local PostgreSQL and artifact backup/restore procedures are documented in `docs/local-backup-restore.md`. The final focused suite passed 14 tests, along with source compilation and whitespace validation. Those checks did not perform a live database restore or touch user data.
- Phase-1 safeguards were committed locally as `c4bbdb0`; the commit was not pushed. No live user-data restore was performed.

## Next validation boundary

Before treating local recovery as operationally proven, perform a user-approved restore exercise using a disposable database with an `idp_restore_` name and a new artifact directory outside the repository. Preserve source-data safeguards and record the result in `BUILD_LOG.md`.

## Phase A checkpoint (foundations)
- Acceptance suite is reuse-independent (41 tests pass twice on one DB); local-backup tests skip symlink/POSIX-mode asserts on Windows with explicit reasons.
- Sandbox/Docling parse output is persisted as digest-verified runs/<run>/parse.json (PARSE_ARTIFACT_RECORDED event); stage-execution trigger uses it, requires source binding, refuses tampered bytes.
- Named M2 gate: tests/acceptance/test_m2_second_sector.py (insurance + trade finance through the same worker).

## Phase B checkpoint (evaluation)
- Calibration: server-computed reports (ECE<=0.10, n>=50, <=30 days, model-matched), migration 019, POST /v1/calibrations (admin). A bare digest no longer routes; model-backed release evaluation needs a stored valid report.
- Held-out gate is stratified by document type (per-type escape/decision metrics required; small strata INCONCLUSIVE; IDP_HELDOUT_MIN_PER_TYPE, default 3).
- fully_loaded_cost_per_accepted_page computed only from explicit inputs; omission/fabrication reported separately.
- `docs/archive/scorecard-proposal.md` awaits user sign-off; no combined score.

## Phase C checkpoint (partial UI)
- PDF page rendering: DONE without new network deps or vendored JS. Pages render server-side in a sandboxed child (pypdfium2, a locked transitive dependency of Docling; not declared directly because uv lock could not run offline), served same-origin as PNG under the existing CSP; the review pane navigates and draws on any PDF page in PDF-point coordinates. Declare pypdfium2 directly when the lock can be refreshed online.
- Evidence-less fields: already surfaced as explicit 'missing evidence' exceptions (run detail missing_evidence + seeding skipped list); unchanged.
- Queue rows show reason-code chips from one correlated aggregate query in list_runs. No combined score added.
- Not verified: browser rendering of the new PDF path (Phase E headless Edge covers JS parse only).

## Phase D checkpoint (Trade Finance samples)
- The Drive zip is strategy/UI material (436 files: mostly PNG/MD/CSV/DOCX); not trade-finance document samples. Content-free run: `docs/trade-finance-sample-report.json` and `docs/trade-finance-sample-report.md` (2026-11-06). Bounded Docling (`--max-parses 2`): 212 rejected at intake (415), 221 image/PDF not parsed after budget, 3 worker attempts failed closed (Docling unavailable), 0 auto-accepted, 1 canonical-parse JSON fixture only. Real-document accuracy still unmeasured until lane-aligned PDF/images or parse artifacts exist locally (not in git).
- New: scripts/run_sample_pack.py; intake now refuses unsupported/mislabelled sources (415); documentary_credit registered as a classifier-only type (extraction_supported=false, not submittable); stage response carries extraction_supported.
- Learning loop end to end on synthetic fixtures: tests/acceptance/test_m5_learning_loop.py.
- Docling could not be run on this machine (fails safe / appears to need model downloads); image/PDF parse unverified.
- Caution: M0 durability tests assume no foreign pending outbox events in the acceptance DB; use a fresh idp_acceptance_* DB after ad-hoc runs.

## Confidence Engine (V4.2) checkpoint (2026-12-08)
- Implemented V4.2 raw confidence signals and immutable `Candidate` SHA-256 digest binding (`src/idp_platform/evaluation/confidence_signals.py`), L2 logistic estimator + monotone `ScalarCalibrator` + exact Clopper–Pearson certification + fail-closed `certify_decision` (`src/idp_platform/evaluation/confidence_engine.py`), and portable `idp.score-artifact/1` `SHADOW_ONLY` scoring (`src/idp_platform/evaluation/score_artifact.py`).
- Fixed null-retry confidence overwrite in `src/idp_platform/providers/domain_harness.py` and added `P0-04A` packet splitting hard zero-gates (`evaluate_packet_split_gates`) in `src/idp_platform/runtime/packet_stages.py`.
- Documented in `docs/confidence-engine.md` and `docs/evaluation-scorecard.md`; verified with `tests/test_confidence_engine.py` and `tests/test_calibration_and_cost.py` (11/11 passing).

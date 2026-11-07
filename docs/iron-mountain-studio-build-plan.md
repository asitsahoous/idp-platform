# Iron Mountain IDP Studio — build plan

**Status:** planned checkpoint, 2026-11-07  
**Integration base:** `main`  
**Product boundary:** local-first, governed document processing. Trade Finance
is the first proving workflow; domain packs remain sector-neutral and versioned.

## Why this plan exists

The existing playground correctly exposes durable runs, evidence, review,
evaluation, candidates, and promotion. It still asks a normal uploader to
choose sector and document type, which is appropriate for deterministic fixture
testing but is not the intended operator experience.

The target is **Iron Mountain IDP Studio**: an upload-first, evidence-first
workspace that detects a document or mixed packet, classifies and splits it,
selects only an immutable registered harness, and gives operators and
developers a clear path to results, review, and APIs.

## Reference study (do not copy)

Authenticated read-only review was performed on 2026-11-07.

### Reducto Studio

Observed: pipeline inventory; one document canvas; composable steps; an
Add-step control; Configure, Result, and Code tabs; visible model/options;
citations; Run; and a separate management surface. The helpful patterns are a
single visual workspace, inline result inspection, a stable pipeline identity,
and a Code/API representation of the same flow.

Public reference: <https://reducto.ai/studio>

### Unsiloed Playground

Observed: quick-start Parse, Extract, Split, and Excel actions; persistent
tool composition; upload or URL intake; Configuration, Result, Timeline, and
API Request views; processing-mode choices; extraction schema editor; saved
schemas; and a jobs/developer area. The helpful patterns are an upload-first
start, task-oriented language, explicit processing lifecycle, and a developer
view colocated with results.

Authenticated reference: <https://app.unsiloed.ai/playground>

No third-party product screenshots, account data, trademarks, source code, or
API keys are committed to this repository. Use the links above and the Drive
screen folders in `CURSOR_HANDOFF.md` for human reference only.

## Non-negotiable product rules

- A normal upload never requires the user to preselect a sector or document
  type.
- Type classification, segmentation, and extraction are distinct durable
  stages. Every stage records source digest, page bounds, version pin,
  provenance, and explicit unknown/ambiguous disposition.
- A document only routes to a harness when its classification and segmentation
  are valid, sufficiently confident by configured policy, and match a
  registered immutable type snapshot.
- Unknown, tied/ambiguous, failed, incomplete, uncalibrated, or evidence-less
  results route to review; none can auto-accept.
- A reviewer override is explicit, tenant-scoped, reasoned, append-only, and
  does not mutate a runtime skill, cell, prompt, rule, route, or model.
- Studio-generated API examples use run IDs and pinned snapshots. They never
  expose a direct configuration-mutation endpoint.
- Learning records, labels, datasets, pattern snapshots, candidates, release
  snapshots, approvals, and routing decisions remain append-only.
- Ollama stays loopback-only. No hosted model path is enabled by Studio.

## Brand and visual language

Use the existing Drive prototype palette:

| Token | Value | Use |
|---|---:|---|
| `--im-navy` | `#0F2440` | shell, navigation, strongest text |
| `--im-blue` | `#174A7E` | primary controls and links |
| `--im-teal` | `#0E9B8B` | active/safe-progress signals |
| `--im-page` | `#F3F5F8` | workspace background |
| `--im-amber` | `#B7791F` | review required |
| `--im-red` | `#C83E4D` | failed/blocked states |

Use an approved Iron Mountain logo/wordmark asset supplied by the product team
or existing repository/Drive brand material. Until such an asset is approved,
render an accessible text wordmark, **Iron Mountain IDP Studio**. Do not pull
an arbitrary web logo into source control.

## Information architecture

```text
Studio home
├── Process                  upload, detect, classify, split, extract
├── Runs                     durable execution history and exceptions
├── Packets                  document completeness and cross-document findings
├── Review                   evidence-grounded corrections and adjudication
├── Evaluate                 immutable scorecards and route comparisons
├── Govern                   candidates, approval, shadow/canary, rollback
└── Developer                API, agent integration, webhooks/events, pins
```

Billing, credits, model-key entry, and direct production configuration editing
are deliberately out of scope for the local Studio.

## Screen specifications

### 1. Studio home / intelligent intake

```text
┌ Iron Mountain IDP Studio ─ Process · Runs · Packets · Review · Developer ┐
│ Local-first processing · data stays on this machine                       │
├───────────────────────────────────────────────────────────────────────────┤
│  Upload document or packet                                                 │
│  [ Drop PDF, image, or supported canonical artifact ] [Choose file]       │
│  Supported types · size limit · source is not sent to a hosted model       │
├──────────────────────────────┬────────────────────────────────────────────┤
│ Recent runs                  │ Needs attention                            │
│ run · detected type · state  │ unknown type · low confidence · conflict   │
└──────────────────────────────┴────────────────────────────────────────────┘
```

- Do not render sector/type selects in the default flow.
- Use a separate “fixture/developer override” drawer, restricted to authorized
  users, for controlled testing only.
- Intake immediately shows byte/MIME validation and source SHA-256; it does
  not falsely claim a type before durable classification exists.

### 2. Detection and split progress

```text
Uploaded packet
  ├─ safety intake       recorded
  ├─ canonical parse     recorded / failed safely
  ├─ classify            proposed type + criteria/evidence
  ├─ split               page-bounded document candidates
  └─ route               registered harness or REVIEW_REQUIRED
```

Show a packet timeline and proposed document cards such as:

`Pages 1–2 · Commercial Invoice · 0.94 · route to v1`  
`Pages 3–4 · Packing List · 0.91 · route to v1`  
`Page 5 · Unknown · evidence insufficient · review required`

Confidence is descriptive and must never itself grant acceptance authority.

### 3. Run workspace

```text
┌ Packet / detected docs ┬ Source page + evidence overlays ┬ Results        ┐
│ Invoice p1–2           │ [page image / PDF render]        │ stages        │
│ Packing list p3–4      │ [bounded boxes and citations]    │ fields        │
│ Unknown p5             │                                   │ findings      │
│                        │                                   │ JSON · API    │
└────────────────────────┴───────────────────────────────────┴──────────────┘
```

- Left pane: source file, packet documents, stage and review chips.
- Center: page navigator and server-rendered image/PDF page. Evidence regions
  link bidirectionally to fields; manual annotations are bounded and
  append-only.
- Right pane: extracted fields, table rows, handwriting abstentions, packet
  findings, immutable pins, and a structured JSON view.
- Every visible value shows either source evidence or an explicit missing
  evidence exception.

### 4. Review workspace

- Preserve original extraction and evidence; show correction as a new record.
- After an edit, require a confirmed reason code or explicit `UNSURE` before
  recording. Optional notes remain optional.
- Permit privileged, reasoned type override and split-boundary correction only
  as a review decision. The next processing attempt uses a new durable run;
  it never edits prior runtime state.
- Surface duplicate/idempotent receipt, decision history, conflict state, and
  admin-only adjudication.

### 5. Developer workspace

- Copyable local API examples for upload, poll/list events, fetch result,
  retrieve source evidence, packet findings, and review-required state.
- Show `run_id`, packet/document IDs, pinned type/cell/skill versions,
  API response schema, and event sequence.
- Provide agent-safe read-only integration patterns: polling and explicit
  event consumption. Do not issue a permanent secret or hosted key from this
  page.

### 6. Evaluate and Govern workspaces

- Metrics remain separate: correctness, grounding, completeness, decision,
  exception, critical escape, latency, and explicit cost inputs.
- Candidate view is read-only until held-out gates and approval conditions are
  satisfied. A candidate cannot serve merely because an operator clicked it.
- Release view distinguishes DRAFT, EVALUATED, INCONCLUSIVE, APPROVED,
  SHADOW, CANARY, ACTIVE, ROLLED_BACK, and DEMOTED. Display why a gate is
  blocked rather than a generic disabled button.

## Runtime/API design

### Automatic intake contract

`POST /v1/intake` (or a backwards-compatible evolution of package intake)
accepts a source plus idempotency key, but no normal-flow type selector. It
creates an `UNCLASSIFIED` package with a durable source artifact and queues a
worker.

The worker performs only these ordered operations:

1. MIME sniff, byte/page/resource limits, source binding.
2. Canonical parse artifact persistence and validation.
3. Classification against registered type taxonomy.
4. Segmentation/split proposals with bounded page ranges.
5. Per-segment classification and disposition.
6. Registered domain binding resolution and immutable execution-context pins.
7. Extraction, validation, packet comparisons, and review parking.

`POST /v1/packages` may retain sector/type fields only for existing fixture,
migration, or authorized developer override compatibility. The UI must not use
them by default.

### Classification policy

- Registered categories describe document type and relevant elements (for
  example, table-heavy, handwriting present), but a category is not a mutable
  prompt entered by an ordinary operator.
- Select a type only if one candidate meets configured threshold, has a
  sufficient margin over alternatives, and has valid page evidence.
- Mixed or repeating sets produce segments; each segment gets its own type
  disposition and source-page range.
- Otherwise record `UNKNOWN` or `AMBIGUOUS`, park for review, and never call a
  type-specific extractor.

### Agent/chat API

Expose read-only, tenant-authorized resources suitable for an agent or chat:

```text
POST /v1/intake
GET  /v1/runs/{run_id}
GET  /v1/runs/{run_id}/events
GET  /v1/runs/{run_id}/result
GET  /v1/runs/{run_id}/evidence
GET  /v1/packets/{packet_id}
GET  /v1/packets/{packet_id}/findings
```

Mutating review decisions remain explicit authenticated human/authorized-agent
operations with idempotency keys, reason requirements, and audit events.

## Delivery sequence

### Blocker 0 — restore durable execution

Fix the current `routing_profile` regression before new UX work. Latest strict
acceptance on 2026-11-07: 44 tests executed; 12 failed and one errored. The
worker raises `Graph routing profile does not match the pinned execution
context`; the playground displays the same issue as `routing_profile:
unpinnable`. Add a regression test that proves a registered fixture package
pins and rehydrates an identical profile through worker execution.

### Module 1 — automatic intake/classify/split (Sol/xhigh)

- Core graph/state/persistence design: unclassified package and segment
  lifecycle, durable stage records, routing rules, overrides, migrations.
- Reuse existing classification/segmentation contracts rather than creating a
  UI-only classifier.
- Add synthetic mixed Trade Finance packet fixtures and unknown/ambiguous page
  fixtures.

### Module 2 — Studio shell and Run workspace (Terra/high)

- Replace normal upload selectors with automatic intake.
- Implement Iron Mountain visual tokens and approved wordmark/logo treatment.
- Add timeline, detected-document cards, source/evidence/result three-pane
  view, and empty/error states.

### Module 3 — review and developer surfaces (Terra/high)

- Add privileged override presentation, evidence annotations, decision receipt,
  run/pin/API panels, and agent-safe endpoint examples.

### Module 4 — evaluation/governance integration (Sol/xhigh for gate wiring)

- Connect the Studio views to existing immutable evaluation, candidate, and
  release data. No shortcut around M5 promotion gates.

### Module 5 — real-document proving and operations (Terra/high)

- Add user-approved, git-ignored Trade Finance PDF/image corpus with a
  manifest of expected types, segments, fields, and evidence—not customer
  data.
- Run parser security cases and full local recovery, restore, cross-tenant,
  replay, rollback, and Compose drills.

## Acceptance gates

1. Uploading a single Commercial Invoice without type input routes it to the
   invoice v1 harness and produces evidence-grounded fields.
2. Uploading a mixed Letter-of-Credit packet produces page-bounded document
   segments and routes all recognized documents separately.
3. Unknown/tied/low-confidence segments are review-required, never accepted.
4. User cannot choose another tenant, reviewer, consent, permission, live
   model, or live harness through the browser/request body.
5. Correction, split/type override, and annotation retain source evidence and
   originals and are idempotent.
6. Agent API result contains pins and evidence, with no hidden hosted call.
7. Packet comparisons wait for required completed lanes and emit findings only.
8. Candidate/release states cannot bypass held-out evaluation, approval,
   freeze, or canary/rollback rules.
9. Strict PostgreSQL acceptance, focused suite, UI smoke, parser security,
   local restore/replay/rollback, and cross-tenant denial all pass.

## Cursor execution prompt

```text
Read CURSOR_HANDOFF.md and docs/iron-mountain-studio-build-plan.md completely.
Use origin/main, start a new codex/ worktree branch, and work one module at a
time. Fix the routing_profile worker regression first; do not start automatic
intake UI work until strict acceptance is green. Build normal intake without
sector/document-type selection: source → parse → classify → split →
per-segment route → pinned extraction → review when uncertain. Preserve all
append-only, evidence, tenant, JWT, calibration, pinning, promotion, and
local-only Ollama invariants. Use the Reducto/Unsiloed/Drive references only
for UX inspiration; never copy product assets, screenshots, source code, or
behavior that permits live mutable runtime configuration. Commit each verified
module locally, then push only when approved. Never modify golden evaluation
fixtures to make a test pass.
```

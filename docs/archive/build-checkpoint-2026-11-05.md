# Build Checkpoint 2026 11 05

## Reviewed local branch stack

1. `codex/m3-stage-records` at `118a5f2` adds immutable classification and
   segmentation stage records. Unknown, ambiguous, failed, and incomplete
   documents cannot receive automatic acceptance.
2. `codex/m2-element-harness-registry` at `078e6e6` adds versioned platform
   element skills, type-by-element cells, and execution-context pins.
3. `codex/m2-table-derived-executor` at `291901a` adds reusable multi-page
   table and deterministic derived-value mechanics, proven through the Bill
   of Lading fixture.
4. `codex/m2-checkbox-presence-executors` adds canonical mark handling and
   evidence-backed presence handling for signatures, stamps, and marks.

The branches form one reviewed linear stack but remain separate worktrees.
They are not merged into `main` by this checkpoint.

## Runtime boundaries now in place

- A package pins its type snapshot, platform element skills, and type-element
  cells. A changed pin fails closed before parsing and extraction.
- Table rows, total-row cross-checks, and deterministic derived values retain
  separate evidence.
- Mark ambiguity is preserved. Presence proves only visible presence, never
  authenticity, legal validity, or authority.
- Human corrections remain append-only learning evidence. No runtime path can
  edit a live skill, cell, rule, model, or route.

## Verification

The latest module passed 27 unit and safety tests plus 20 isolated PostgreSQL
acceptance tests. The acceptance suite covers recovery, fencing, review
resume, packet and stage behavior, tenant isolation, and fail-closed
element-cell pin mismatches.

## M2.6 implementation in this worktree

- `FreeText` now extracts only cell-declared, bounded `text_block` regions in
  their configured order and preserves one evidence record per source span.
- `Handwriting` now reads canonical, line-bounded `handwriting_region` records.
  It preserves line confidence and produces explicit abstentions below the
  immutable cell threshold rather than guessing text.
- The Certificate of Insurance synthetic lane now executes both capabilities
  through the shared worker path, with distinct type-by-element cells and the
  same immutable platform skill snapshots.

## Next modules

1. Add a candidate service that turns adjudicated evidence into versioned,
   non-live skill/cell proposals with lineage and evaluation inputs.
2. Build the remaining Trade Finance document lanes and packet comparisons.

## M3 Commercial Invoice lane

- Added the `trade_finance/commercial_invoice/v1` synthetic fixture pack and
  registered it through the shared pinned declarative harness.
- It extracts only labeled invoice number, beneficiary, currency, canonical
  invoice total, and ports; cross-document comparisons remain deferred.

## M3 Packing List lane

- Added a registered packing-list fixture with row-evidenced goods extraction
  and deterministic gross-weight derivation. Packet-level weight comparison is
  still deferred until all required Letter-of-Credit documents are available.

## M3 Insurance Document lane

- Added `trade_finance/insurance_document/v1`, independently from the
  element-harness Certificate of Insurance fixture.
- The deterministic lane preserves evidence for declared policy, party,
  currency, amount, and stated basis fields. It makes no validity or
  adequacy claim; the later packet comparison owns that decision.

## M3 Certificate of Origin lane

- Added `trade_finance/certificate_of_origin/v1` with pinned Text,
  CheckboxMarks, and Presence skills. The lane preserves the parser's mark
  state and declared chamber-stamp evidence without inferring authority,
  validity, origin compliance, or party-name consequences.

## M3 Letter-of-Credit packet comparisons

- Added deterministic comparison of the declared five-document presentation
  only after every required document reaches durable completion. Completed-run
  manifests are SHA-256 verified before their grounded field evidence is read.
- Append-only comparison results cover ports, gross weight, beneficiary-name
  variance, and insurance coverage. A variance creates an evidence-linked
  `OPEN` review finding and moves the packet only to `REVIEW_REQUIRED`; it
  never accepts, rejects, or otherwise decides the presentation.

## Parser sandbox checkpoint

- Local Docling parsing is isolated in a child process and accepts only
  magic-byte-sniffed PDF/image sources. Saved canonical fixtures remain the
  deterministic baseline. Parser output must retain source digest/provenance
  and pass the same canonical artifact validator before execution continues.

## M4 candidate foundation checkpoint

- Worktree and branch: `codex/m4-candidate-foundation`, based on the committed
  M2.6 Free Text and Handwriting module.
- Added migration 009 for append-only candidate snapshots; candidate records
  are immutable `DRAFT` objects and have no serving, promotion, or runtime
  mutation path.
- The repository derives eligibility from stored evidence only: it requires
  `GOLD` correction/adjudication, explicit `candidate_generation` permission,
  matching element kind, and the required training consent. Platform element
  candidates require platform-element-training consent; type-cell candidates
  may use tenant or platform training consent.
- Added draft-only candidate create/list HTTP interfaces. The M4 OIDC review
  surface, label/dataset registries, promotion, evaluation gates, and any
  runtime adoption remain out of scope and unimplemented.
- Validation: compile checks, whitespace diff checks, and 22 strict
  real-PostgreSQL acceptance tests pass. Coverage includes source-type binding,
  cross-type denial, idempotent replay, append-only storage, draft-only API
  response, and tenant-scoped candidate listing.

## M4 OIDC authorization checkpoint

- `codex/m4-oidc` replaces API tenant-header authority with a signed OIDC
  bearer principal. `/v1/` fails closed on missing or invalid authentication;
  tenant scope, reviewer identity, consent, and candidate permission come
  only from verified claims.
- Production configuration accepts a single RS256 public-key or JWKS trust
  source. The deterministic HS256 issuer is explicit local/test-only.
- Review, correction, and candidate operations require `reviewer` or `admin`.
  Request bodies cannot select another reviewer or grant consent or permission.
- This checkpoint does not include the field-occurrence review surface,
  label/dataset registries, or M5 promotion controls.

## M4 field review checkpoint

- Migration 012 creates immutable field-occurrence, field-review-decision,
  and field-adjudication ledgers. Each correction retains original value and
  parser-grounded regions.
- The local authenticated `/review/packages/{run_id}` surface renders stored
  occurrences and decisions. Reviewers can correct; only admins adjudicate.
- Decisions and adjudications are non-serving: no runtime configuration can be
  changed through these endpoints. Label and dataset registries remain next.

## M4 label and dataset checkpoint

- Migration 013 adds immutable labels and hash-pinned dataset snapshots.
- Labels can only derive from an adjudicated correction at `GOLD` or
  `REVIEWED` quality, with run/occurrence/evidence lineage preserved.
- Dataset snapshots are tenant-scoped `DRAFT` membership records; they remain
  absent from all runtime paths and require later M5 evaluation/promotion.

## Integration and evaluation checkpoint

- The reviewed, linear integration branch is `codex/evaluation-runner` at
  `d4a634d`; it is pushed to `origin` and has a clean working tree.
- Evaluation manifests and model-attempt records are immutable. The
  `idp fixture-compare-local` command compares a fixture baseline with a
  loopback Ollama proposal. Without a separate valid calibration pin, the
  proposal route is `REVIEW_REQUIRED` and has no decision authority.
- Final integration verification passed: 30 strict PostgreSQL acceptance tests
  and 23 focused regression/safety tests. The logged worker exception in the
  intentional pin-tampering test is expected and asserted as fail-closed.

## M5 playground planning checkpoint

- `docs/m5-playground-promotion-plan.md` is the decision-complete handoff for
  the remaining local-first M5 implementation.
- It adds a unified operator/developer playground with evidence overlays and
  bounded HITL image annotation, append-only pattern memory, governed
  promotion, local operations, and Compose acceptance drills.
- Cursor and Claude Code continuation prompts are in `CURSOR_HANDOFF.md`.

## M5 visual-reference checkpoint

- The Google Drive contains no hosted native Figma design file. It does contain
  an editable SVG Figma-import pack for architecture figures, plus exported
  product screens organized by PRD epic and a self-serve playground prototype.
- The screen folders cover Review Queue/HITL, Router + Verification,
  Evaluation Harness + Corpus, Version Pinning, MCP + Developer Surface,
  Label Flywheel, and the Self-Serve Playground. Their direct links and the
  implementation instruction are recorded in `CURSOR_HANDOFF.md`.
- These images are the M5 visual reference for workflow and hierarchy. They do
  not override repository safety invariants, append-only records, source
  evidence requirements, or the promotion plan.

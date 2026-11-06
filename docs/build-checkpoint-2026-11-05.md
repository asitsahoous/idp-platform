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

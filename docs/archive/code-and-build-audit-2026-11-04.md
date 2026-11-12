# Code and Build Audit — 2026-11-04

## Verdict

The repository is a useful sector-neutral architecture and Trade Finance fixture prototype. It is not yet a completed M0/M1 platform baseline. M0 durability must be closed before M2 reusable-elements or additional-sector work begins.

## Confirmed working direction

- LangGraph provides explicit orchestration and PostgreSQL provides checkpoints.
- Business events, outbox dispatch, immutable artifacts, type pins, and model/parser ports are separated.
- Trade Finance Bill of Lading is the first fixture, while shared packages remain sector-neutral in intent.
- Learning evidence is isolated from online mutation; automatic training and promotion remain disabled.

## Blocking findings and disposition

1. Package startup failed because the graph registry was outside `src/idp_platform`; corrected.
2. Lease acquisition could race and release reset the fencing generation; corrected with an atomic conditional upsert and retained lease rows.
3. Business state claimed a parked review before the interrupt checkpoint was known durable; corrected so parking is published after synchronous graph interruption.
4. Type digests included Python bytecode and executable fixture code; generated/runtime Python files are now excluded. A manifest-based pack format remains the target.
5. Artifact files were visible before writes completed; corrected with private staging, file fsync, atomic create-only publication, and directory fsync.
6. Checkpoint writes still need lease-token fencing and heartbeat/recovery semantics. This keeps M0 open.
7. Initial-dispatch recovery still needs to inspect and continue an existing checkpoint rather than blindly fresh-invoking state.
8. The fixture extractor is hardcoded to fixture element IDs. Production execution must fail closed to the exact fixture until a real extractor exists.
9. The 15/15 report measures fixture value and element-ID agreement, not quote/geometry/source-region grounding. Documentation must use that narrower meaning.
10. Tenant, reviewer, consent, and gold-label attributes are unauthenticated local assertions. Learning consumption stays disabled.
11. Package-level review is demonstrative; governed readiness requires occurrence-addressed decisions, claims, corrections, and authorization.
12. There is no executable test suite or CI workflow yet. The source blueprint's termination/recovery acceptance checks remain open.

## Correct build order

1. Close M0: fenced checkpointer, lease renewal, checkpoint-aware recovery, failure classification, durable park/resume acceptance.
2. Close fixture M1: exact-fixture boundary, real evidence validation, honest independent scoring, field-level review contract.
3. Establish a local Git WIP baseline, private remote, and protected integration flow.
4. Parallelize only non-overlapping worktrees with separate databases and artifact roots.
5. Continue M2 reusable elements, M3 packet verification, then M4 learning plane.

## Git status at audit time

- Git and authenticated GitHub access are available for `asitsahoous`.
- `main` is unborn; all repository files are untracked.
- No remote, commits, Git worktrees, or GitHub Actions workflows exist.
- Previous parallel activity was read-only agent review, not parallel Git development.
- A remote should be private because the repository contains strategy-derived architecture. Remote creation awaits the final audited WIP baseline and explicit repository visibility/name confirmation if the default `asitsahoous/idp-platform` is not accepted.

## Parallel branch policy

- Single-owner stream: graph topology, state schema, worker, persistence, and ordered migrations.
- Safe parallel stream after baseline: documentation/evaluation contract.
- Later worktrees: `codex/m0-durability`, `codex/m1-evidence`, then milestone branches after their predecessor gates close.
- Every worktree receives its own virtual environment, PostgreSQL database, `IDP_DATABASE_URL`, and artifact root.

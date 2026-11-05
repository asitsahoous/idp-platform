# Application Completion Plan

## Definition of complete

Completion means a secure, observable, sector-neutral document-processing
platform with a governed Trade Finance proving path and a versioned extension
contract for new sectors. It does not mean pre-authoring every industry's
schemas and rules.

## Required delivery sequence

1. **M0 acceptance and CI** — prove duplicate intake, lease takeover, stale
   checkpoint fencing, kill/restart recovery, review races, and attempt replay.
2. **M2 reusable elements and parser boundary** — registry-driven packs,
   canonical parse contract, declared evidence/retry policies, and a second
   synthetic sector without graph forks.
3. **M3 package workflow** — classification, segmentation, document records,
   packet completeness, and Trade Finance set-scoped checks.
4. **Evaluation and routing** — immutable held-out manifests, separate quality
   measures, calibrated routing, cost records, and fail-closed uncertainty.
5. **M4 secure review and learning ingestion** — verified identity, tenant and
   reviewer authorization, occurrence-level decisions, correction,
   adjudication, labels, datasets, and candidates.
6. **M5 promotion and operations** — immutable candidates, human approval,
   shadow/canary, rollback, tripwire demotion, monitoring, retention, and
   deployment procedures.

## Non-negotiable guards

- Graph topology, state, persistence, worker behavior, and migrations have one
  owner at a time.
- Existing checkpoint threads never receive fresh initial input.
- A graph side effect never shares an interrupt node.
- New graph/state semantics require a build pin change; incompatible parked
  work quarantines instead of resuming unsafely.
- Domain packs are declarative; executable adapters live outside them.
- Corrections do not alter runtime behavior or train models without governed
  eligibility, evaluation, and promotion.

See `docs/multi-editor-development.md` for the required working protocol.

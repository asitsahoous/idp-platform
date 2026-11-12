# M5 local playground, promotion, and operations plan

> Canonical M5 overview: [m5-evaluation-gates-promotion-ops.md](m5-evaluation-gates-promotion-ops.md). This file is the original playground/promotion plan; shipped behavior is described there.

## Goal

Complete the local-first proving environment on top of
`codex/evaluation-runner`: an authenticated operator/developer playground plus
a governed M5 promotion plane. The loop must be runnable entirely on a laptop:

`upload → parse/extract → inspect evidence → HITL correct/annotate → adjudicate → label/dataset → candidate → held-out evaluation → approve → shadow/canary → rollback/demote`.

No hosted-model API, cloud document transfer, automatic runtime mutation, or
automatic promotion is in scope.

## Playground

- Serve `/playground` from FastAPI; keep the server-rendered local UI and do
  not introduce a separate frontend build system.
- Provide package/document upload, execution status, packet assembly/findings,
  run events, immutable pins, artifacts, evaluation results, candidate state,
  and promotion status.
- Render PDF/image pages locally with parser/extraction bounding boxes and
  show field value, exception/confidence, provenance, and evidence together.
- Support accept, correct, missing, ambiguous, unsupported, and escalate
  outcomes. A correction can edit text and draw/adjust a bounded evidence box.
- Persist every annotation as a *new* append-only evidence region linked to the
  original artifact hash/page/coordinates/reviewer/time. Original extraction
  and evidence never change.

## HITL memory and learning

- Persist a controlled reason code. The UI may suggest one based on the
  interaction, but the reviewer confirms it or selects `UNSURE`; optional notes
  are not treated as trusted taxonomy.
- Short-term review context is per run and explains the current document only.
  It does not alter a future run.
- Long-term pattern aggregation is append-only, tenant-scoped, and grouped by
  document type × element type × type-element cell × layout/source family.
- Pattern discovery may create a reviewable governed candidate only. It cannot
  edit prompts, skill files, cells, rules, routes, or models.

## Promotion plane

- Add immutable release snapshots pinning candidate, dataset, held-out
  evaluation, calibration, runtime configuration, and approval record.
- Implement `DRAFT`, `EVALUATED`, `INCONCLUSIVE`, `APPROVED`, `SHADOW`,
  `CANARY`, `ACTIVE`, `ROLLED_BACK`, and `DEMOTED` lifecycle states.
- Require lineage/consent, sealed held-out evaluation, no critical escape,
  valid calibration for model-backed work, authorized human approval, and no
  learning freeze before serving.
- Record deterministic shadow/canary decisions append-only. Shadow has no
  decision authority; canary is bounded and reversible.
- Demote automatically on custody/provenance failure, invalid pin, critical
  escape, immutable-rule violation, safety regression, or operational
  degradation. Add explicit rollback and learning-freeze controls.

## Operations and packaging

- Add JSON logs, run/request correlation, Prometheus-compatible metrics, audit
  export, retention policy records, replay/recovery commands, and Compose.
- Compose includes PostgreSQL, API, worker, local artifact volume, Ollama
  connectivity, and metrics endpoint. Cloud manifests/interfaces may be added
  without deploying any cloud environment.

## Execution order and validation

1. Playground upload/status/artifact/evidence pages.
2. HITL text correction, reason confirmation, and bounded image annotation.
3. Pattern memory aggregation and candidate proposal generation.
4. Release snapshots, held-out gates, approval, freeze, and lifecycle state.
5. Shadow/canary routing, rollback, and tripwire demotion.
6. Logs, metrics, audit, retention, Compose, recovery/replay drills.

Each step gets an isolated `codex/` worktree and a local commit. Core graph,
state, persistence, routing, and HITL safety design use 6.1 Sol/xhigh;
functional integration uses 6.1 Terra/high; bounded fixtures/manifests use
Luna/low. Commits are pushed only after the integrated M5 review.

Acceptance requires page-overlay HITL correction, append-only provenance,
cross-tenant/role/consent/calibration denial, promotion-gate denial, deterministic
shadow/canary, reproducible rollback/demotion, audit export, restore/replay,
Compose smoke testing, and the existing strict PostgreSQL/regression suites.

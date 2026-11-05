# Cursor Handoff

## Start here

The remote is `https://github.com/asitsahoous/idp-platform.git`. Do **not**
start feature implementation from `main`: it intentionally contains the
canonical plan/status protocol but not the unmerged feature chain.

```sh
git fetch origin
git switch --track origin/codex/m2-declarative-extractor
git switch -c codex/<next-module>
```

Read, in order:

1. `STATUS.md`
2. `docs/application-completion-plan.md`
3. `docs/multi-editor-development.md`
4. `BUILD_LOG.md`

## Goal

Complete a secure, observable, sector-neutral IDP platform. Trade Finance is
the first proving workflow; a second Insurance fixture proves the shared
extension path. Do not claim a production system or all-sector support until
the stated gates pass.

## Current feature-chain tip

`origin/codex/m2-declarative-extractor` at `245ece5` is the latest pushed
implementation tip. Its ancestors include:

- `3bd62fb` domain-configured retry budgets
- `215b971` canonical parse-artifact validation
- `4d6567d` registry-driven fixture CLI
- `5d23afa` registered domain bindings and Insurance fixture
- `1a0950e` operations probes and static CI
- M0/M1 persistence, review, grounding, and attempt-ledger work

## What is implemented

- Lease-fenced PostgreSQL checkpoints, outbox, durable attempt ledger, and
  checkpoint-aware recovery.
- Pinned graph/type/policy/element contracts with version-skew quarantine.
- Registered packs for Trade Finance Bill of Lading and Insurance Certificate
  of Insurance.
- Canonical saved-parse JSON validation, evidence grounding, declarative retry
  budgets, and declarative simple Text/Presence extraction.
- Static CI, status dashboard, and Git worktree protocol.

## What is not complete

- M0 executable acceptance scenarios: crash/restart, takeover, concurrent
  dispatch, review-race, and attempt replay.
- M2 runtime proof for the second sector; generic Table/Derived extraction.
- M3 package classification/segmentation/completeness and packet checks.
- Authentication/authorization, real parser/OCR, calibrated routing, secure
  review UI, learning promotion, monitoring, and deployment gates.

## Immediate next module

Implement **M0 executable acceptance and integration checks** before expanding
M3. Keep this as one branch/module. It must exercise the existing worker,
repository, and checkpointer instead of replacing them. Update `STATUS.md`,
`BUILD_LOG.md`, and the relevant plan checkpoint after the module passes.

## Constraints

- Core graph/state/routing/HITL/persistence: GPT-6.1 Sol, very high effort.
- Functional adapters/API/provider work: GPT-6.1 Terra, high effort.
- Boilerplate/fixtures/commit mechanics: GPT-6 Luna, low effort.
- Use one owner for graph topology, state, worker, persistence, and ordered
  migrations. Parallelize only non-overlapping work.
- Do not execute Python from a domain pack. Do not fresh-invoke initial input
  into a checkpointed thread. Do not place side effects in an interrupt node.
- The current fixture is deterministic. Do not reuse its reservation-adoption
  semantics for external model/provider calls without idempotency or explicit
  unknown-result reconciliation.

## Verification and integration

Each module follows: implementation → independent verification → core review
when applicable → focused commit/push → status/checkpoint update. Keep feature
work on `codex/<milestone>-<scope>` branches; merge to `main` only once the
milestone exit criteria in the completion plan are met.

# Cursor Handoff

## Start here

The remote is `https://github.com/asitsahoous/idp-platform.git`. Do **not**
start feature implementation from `main`: it intentionally contains the
canonical plan/status protocol but not the unmerged feature chain.

```sh
git fetch origin
git switch --track origin/codex/m3-packet-foundation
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

`origin/codex/m3-packet-foundation` at `b9a5471` is the latest pushed
implementation tip. Its direct dependency chain includes:

- `87c9414` M0 worker crash recovery and strict checkpoint serialization
- `d59fc99` M0 real-PostgreSQL acceptance suite and CI database job
- `245ece5` declarative simple-field extraction

- `3bd62fb` domain-configured retry budgets
- `215b971` canonical parse-artifact validation
- `4d6567d` registry-driven fixture CLI
- `5d23afa` registered domain bindings and Insurance fixture
- `1a0950e` operations probes and static CI
- M0/M1 persistence, review, grounding, and attempt-ledger work

## What is implemented

- Lease-fenced PostgreSQL checkpoints, outbox, durable attempt ledger, and
  checkpoint-aware recovery, now exercised through a real worker process
  termination/recovery test and a strict MessagePack serde allow-list.
- Pinned graph/type/policy/element contracts with version-skew quarantine.
- Registered packs for Trade Finance Bill of Lading and Insurance Certificate
  of Insurance.
- Canonical saved-parse JSON validation, evidence grounding, declarative retry
  budgets, and declarative simple Text/Presence extraction.
- Static CI, status dashboard, and Git worktree protocol.
- Nine real-PostgreSQL acceptance scenarios, including duplicate intake,
  concurrent leases/review replay, stale fencing, attempt replay, worker
  crash recovery, durable park/resume, and a partial Letter-of-Credit packet.
- Packet runs, packet-document records, append-only packet events, and a
  pinned declarative Letter-of-Credit manifest. Incomplete packets are
  explicit and comparison rules remain deferred.

## What is not complete

- M2 runtime proof for the second sector; generic Table/Derived extraction.
- M3 classification/segmentation records, remaining Trade Finance document
  types, and versioned packet comparison execution.
- Authentication/authorization, real parser/OCR, calibrated routing, secure
  review UI, learning promotion, monitoring, and deployment gates.

## Immediate next module

Implement **M3 classification and segmentation records** as a single module.
Preserve parent source hashes, original-page references, explicit unknown and
ambiguous dispositions, and independent document status. Do not execute any
Letter-of-Credit comparison until its pinned manifest's required documents are
all present and completed. Update `STATUS.md`, `BUILD_LOG.md`, and the
relevant plan checkpoint after the module passes.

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

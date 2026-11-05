# IDP Platform Status

Canonical plan: `docs/application-completion-plan.md`.
Canonical multi-editor protocol: `docs/multi-editor-development.md`.

## Current baseline

`main` is the audited WIP baseline. Feature work is committed and pushed on
private GitHub branches, then reviewed and integrated in dependency order.

## Completed, pushed modules

| Module | Branch | Commit |
|---|---|---|
| Durable checkpoints, fencing, and recovery | `codex/m0-durability` | `ea75ecf` |
| State contracts and graph pins | `codex/m0-state-contracts` | `2e3e977` |
| Fixture safety and evidence metrics | `codex/m1-fixture-safety` | `c6d0dae` |
| Evidence grounding | `codex/m1-grounding-contract` | `e1ecee8` |
| Durable attempt ledger | `codex/m1-attempt-ledger` | `3f54c75` |
| Operations probes and static CI | `codex/m0-ops-hardening` | `1a0950e` |
| Registered domain bindings, Insurance fixture | `codex/m2-domain-registry` | `5d23afa` |
| Registry-driven fixture CLI | `codex/m2-generic-fixture-cli` | `4d6567d` |
| Canonical parse validation | `codex/m2-parser-contract` | `215b971` |
| Domain-configured retry budgets | `codex/m2-attempt-budgets` | `3bd62fb` |
| Declarative element contracts | `codex/m2-element-contract` | `81d7277` |
| Declarative simple-field extractor | `codex/m2-declarative-extractor` | `245ece5` |
| M0 real-PostgreSQL acceptance suite | `codex/m0-acceptance-suite` | `d59fc99` |
| M0 worker crash recovery and strict checkpoint serde | `codex/m0-worker-recovery` | `87c9414` |
| M3 durable packet foundation | `codex/m3-packet-foundation` | `b9a5471` |

## Next module

Next: M3 explicit classification/segmentation records, then versioned
Letter-of-Credit comparison execution once required documents are complete.

## Open milestone gates

- M0: durability/recovery, takeover, review-resume, attempt replay, and strict
  checkpoint serialization are covered by an eight-scenario real-PostgreSQL
  suite. Backup/restore operational documentation remains open.
- M2: implementation is materially advanced but **not milestone-complete**:
  the second-sector end-to-end acceptance run was not performed, and the
  generic extractor currently supports only simple Text/Presence fields.
  Table/Derived behavior remains specialized behind the same registry.
- M3: a packet policy, immutable digest, packet-document membership, and
  incomplete-packet reporting exist. Classification/segmentation stages and
  set-comparison execution are not implemented.
- M4–M5: see the canonical plan.

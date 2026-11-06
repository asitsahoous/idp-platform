# Project status

## M5 checkpoint — 2026-11-06 (branch `codex/m5-playground`, local commits only, not pushed)

- M5.1–M5.6 are implemented and verified locally: playground (upload, pins, artifacts, evidence), HITL review with bounded image annotations, append-only pattern memory with inert proposals, governed release snapshots (held-out gate, server-side evaluation judgement, separate approver, learning freeze, lifecycle graph), shadow/canary decisions with tripwire demotion, and operations (JSON logs, `/metrics`, hash-chained audit export, retention policy records, recovery report, Compose stack).
- M3 classifier/splitter execution: deterministic local marker rules in `runtime/packet_stages.py`; fail-closed, advisory stage records only (unit-tested; not yet wired to an HTTP trigger).
- M0 restore drill performed 2026-11-06 against disposable `idp_drill_*`/`idp_restore_*` databases and a new artifact directory; table inventory and artifact SHA-256 matched. See `BUILD_LOG.md`.
- Verification: 36 PostgreSQL acceptance tests (fresh `idp_acceptance_*` database each run — a reused database fails older tests that assume a clean state) and the 23-test focused suite pass. `tests/test_local_backup.py` has 5 Windows-only failures (symlink/permission semantics) unrelated to this work.
- Not verified: Docker Compose (Docker unavailable on this machine); real OIDC/JWKS against an external IdP; automatic `INVALID_PIN` tripwire path needs a tampered-pin fixture that append-only triggers prevent creating.
- The pasted GitHub PAT in the original chat must be revoked by the user. Push and merge need explicit approval.

## Current state — 2026-11-05

- M0 worker durability acceptance and the M3 packet persistence foundation are implemented in this worktree; see `BUILD_LOG.md` for scope and remaining milestone boundaries.
- Local M3 checkpoint: immutable classification and segmentation stage records and the packet/document-stage API are implemented and locally verified with 19 passing PostgreSQL acceptance tests. This module is not committed or pushed yet. The next M3 implementation scope is actual classifier/splitter execution or additional document lanes.
- Phase 1 governance closure is documented: Git mutations require explicit, operation-specific user approval, and model routing follows the Sol/Terra/Luna policy in `docs/model-reasoning-allocation.md`.
- Local PostgreSQL and artifact backup/restore procedures are documented in `docs/local-backup-restore.md`. The final focused suite passed 14 tests, along with source compilation and whitespace validation. Those checks did not perform a live database restore or touch user data.
- Phase-1 safeguards were committed locally as `c4bbdb0`; the commit was not pushed. No live user-data restore was performed.

## Next validation boundary

Before treating local recovery as operationally proven, perform a user-approved restore exercise using a disposable database with an `idp_restore_` name and a new artifact directory outside the repository. Preserve source-data safeguards and record the result in `BUILD_LOG.md`.

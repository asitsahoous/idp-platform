# Project status

## Current state — 2026-11-05

- M0 worker durability acceptance and the M3 packet persistence foundation are implemented in this worktree. The latest logged M0/M3 validation is a nine-test run against an isolated PostgreSQL database; see `BUILD_LOG.md` for scope and remaining milestone boundaries.
- Phase 1 governance closure is documented: Git mutations require explicit, operation-specific user approval, and model routing follows the Sol/Terra/Luna policy in `docs/model-reasoning-allocation.md`.
- Local PostgreSQL and artifact backup/restore procedures are documented in `docs/local-backup-restore.md`. The final focused suite passed 14 tests, along with source compilation and whitespace validation. Those checks did not perform a live database restore or touch user data.
- Phase-1 safeguards were committed locally as `c4bbdb0`; the commit was not pushed. No live user-data restore was performed.

## Next validation boundary

Before treating local recovery as operationally proven, perform a user-approved restore exercise using a disposable database with an `idp_restore_` name and a new artifact directory outside the repository. Preserve source-data safeguards and record the result in `BUILD_LOG.md`.

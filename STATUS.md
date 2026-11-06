# Project status

## Current state — 2026-11-05

- M0 worker durability acceptance and the M3 packet persistence foundation are implemented in this worktree; see `BUILD_LOG.md` for scope and remaining milestone boundaries.
- Local M3 checkpoint: immutable classification and segmentation stage records and the packet/document-stage API are implemented and locally verified with 19 passing PostgreSQL acceptance tests. This module is not committed or pushed yet. The next M3 implementation scope is actual classifier/splitter execution or additional document lanes.
- Phase 1 governance closure is documented: Git mutations require explicit, operation-specific user approval, and model routing follows the Sol/Terra/Luna policy in `docs/model-reasoning-allocation.md`.
- Local PostgreSQL and artifact backup/restore procedures are documented in `docs/local-backup-restore.md`. The final focused suite passed 14 tests, along with source compilation and whitespace validation. Those checks did not perform a live database restore or touch user data.
- Phase-1 safeguards were committed locally as `c4bbdb0`; the commit was not pushed. No live user-data restore was performed.

## Next validation boundary

Before treating local recovery as operationally proven, perform a user-approved restore exercise using a disposable database with an `idp_restore_` name and a new artifact directory outside the repository. Preserve source-data safeguards and record the result in `BUILD_LOG.md`.

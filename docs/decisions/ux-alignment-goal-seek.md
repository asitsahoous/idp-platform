# Decision: Drive UX alignment goal-seek (2026-11-09)

**Source plan:** [drive-ux-alignment-final-plan.md](../drive-ux-alignment-final-plan.md) §11  
**Locked row:** **Balanced** extended to full plan execution (Waves 1–3, phases 0–5, parked preview drawer).

| Knob | Choice |
|------|--------|
| Epic coverage in v1 | Wave 1 + 2 + Wave 3 (read-only) + parked preview links |
| Visual fidelity | Tokens + layout grid + component parity with folder 09 prototype |
| Self-serve chrome | Explainers only (Epic 4 / 6.5); no mock billing or keys UI |
| SI partner (Epic 7) | 7.4 evaluate compare copy only |
| Navigation | Consolidated Studio tabs + KPI strips where Drive stories require |
| Frontend stack | Static JS (FastAPI-served) |
| Acceptance | `m0-acceptance` green + journey scripts + screen traceability doc |

**Non-negotiables (unchanged):** append-only review/promotion, no one-click promote/rollback, no self-serve keys/credits in UI, honest nulls and SLA.

**Evidence:** PRs [#30](https://github.com/asitsahoous/idp-platform/pull/30), [#31](https://github.com/asitsahoous/idp-platform/pull/31) merged to `main`; checklist [drive-ux-completion-checklist.md](../drive-ux-completion-checklist.md).

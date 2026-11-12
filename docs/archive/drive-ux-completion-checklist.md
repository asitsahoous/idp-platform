# Drive UX alignment — completion checklist

**Plan:** [drive-ux-alignment-final-plan.md](drive-ux-alignment-final-plan.md)  
**Status:** **COMPLETE** on `main` (PRs [#30](https://github.com/asitsahoous/idp-platform/pull/30)–[#33](https://github.com/asitsahoous/idp-platform/pull/33); E2E [#33](https://github.com/asitsahoous/idp-platform/pull/33), [#38](https://github.com/asitsahoous/idp-platform/pull/38))  
**Goal-seek:** [decisions/ux-alignment-goal-seek.md](decisions/ux-alignment-goal-seek.md)

## Phases (§10)

| Phase | Exit criterion | Evidence |
|-------|----------------|----------|
| 0 | Tokens + Process grid; tests green | `playground.css`, `m0-acceptance` on `main` |
| 1 | 6.4 + 09; Journey A + E | [journey-scripts](drive-ux-journey-scripts.md), [journeys](iron-mountain-idp-user-journeys.md) |
| 2 | Epic 01 1.1–1.3, 1.6–1.8 | UI + [epic01 walkthrough](drive-ux-epic01-sequence-walkthrough.md) |
| 3 | Evaluate + Govern 03, 05, 11 | Evaluate/Govern/run provenance in `playground.js` |
| 4 | Packets mixed_lc | `#/packets` CTA + Split lab |
| 5 | Parked preview drawer | `roadmap2027Drawer()` — links only |

## Waves

| Wave | Scope | Done |
|------|-------|------|
| 1 | 01 partial, 06.4, 09, journeys, packets entry | Yes |
| 2 | 03, 05, 11 | Yes |
| 3 | 02, 6.2, 7.4, 12.1 browse | Yes |

## Success metrics (§12)

| # | Metric | Verification |
|---|--------|----------------|
| 1 | Spine: one `run_id` upload → review → API | Journey A script |
| 2 | Governance: no promote/keys/credits UI | `test_m5_playground_ui` static invariants |
| 3 | Honesty on disabled controls | warn banner, NOT_CONFIGURED, SLA not configured |
| 4 | Drive traceability | [drive-ux-screen-traceability.md](drive-ux-screen-traceability.md) |
| 5 | Regression | CI `m0-acceptance` **49/49**; `journey_qa.py` A–E; `ui_smoke.py` green |

## References

- [screen inventory](iron-mountain-idp-screen-inventory.md)
- [scorecard copy](scorecard-proposal.md)
- [drive index](drive-index.md)

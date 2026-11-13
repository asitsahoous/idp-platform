# Drive → GitHub derived documentation

This page answers: which Google Drive files must exist as Markdown in `docs/`, and which stay on Drive.

**Drive root:** [IDP 2027 Strategy](https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel)  
**Full inventory (links only):** [drive-index.md](drive-index.md)  
**Engineering mirror folder:** [04 · GitHub idp-platform engineering sync](https://drive.google.com/drive/folders/1566YOAiY9PAtOXmLRclCAXAF_G2Qa7FP)

## Source hierarchy

When Drive and the repo disagree:

1. November 4 alignment decisions (restated in the Engineering Brief)
2. Implementation Blueprint (Drive markdown)
3. Architecture v3 (Drive markdown)
4. PRD (Drive; active-milestone stories only)
5. Strategy / decks / screens (context, never build instructions)
6. **Runtime behavior** is always what `main` implements. Specs in this folder describe that code.

If a conflict survives this list, stop. Do not pick silently.

## Derived in this repository (keep)

These Drive artifacts have (or should have) a GitHub page because builders and CI use them.

| Drive artifact | GitHub file | Why it is here |
|---|---|---|
| Architecture (markdown source) | [architecture.md](architecture.md) (runtime boundary) + [learning-loop.md](learning-loop.md) (boxed picture) | Local M0/M1 path and learning-plane diagram as implemented |
| Standing Contracts (markdown source) | [standing-contracts.md](standing-contracts.md) | Improvement report, domain pack, packet proof, forensic signal |
| START HERE — Coding Agent Brief | [CURSOR_HANDOFF.md](../CURSOR_HANDOFF.md) + this page | Agent entry; M0-only instructions in the brief are historical |
| Implementation Blueprint §12 milestones | [m0](m0-durable-execution-foundation.md) … [m5](m5-evaluation-gates-promotion-ops.md), [BUILD_COMPLETE.md](BUILD_COMPLETE.md) | One spec file per milestone, including gates |
| 03 / 03 Build Contract — Bill of Lading | `src/idp_platform/domains/trade_finance/bill_of_lading/v1/` | Skill, schema, fixtures, rules in code |
| 01 · Figures (selected PNG) | [figures/continual-learning/](figures/continual-learning/README.md) | Embedded in the master guide |
| 08 / 09 PRD story screens + playground | [drive-ux-screen-traceability.md](drive-ux-screen-traceability.md), [drive-ux-journey-scripts.md](drive-ux-journey-scripts.md), Studio docs | UX acceptance against Drive screens |
| Continual Learning Google Doc (2026-11-12) | [learning-loop.md](learning-loop.md), HTML/Word exports | Shareable guide; Markdown is canonical |
| Four-score eval grouping | [evaluation-scorecard.md](evaluation-scorecard.md) | PRD story 3.2; never a combined score |

## Stay on Drive (do not copy wholesale)

| Drive area | Why it stays |
|---|---|
| 01 Strategy, 02 Leadership, 05 GTM, 06 Competitive, 07 Partner HTML, 10 Customer, 11 Interviews | Strategy / GTM / recordings. Index only. |
| Architecture v3 full text (~125 KB) and Implementation Blueprint (~70 KB) | Parent design. Repo pages extract what the code implements. |
| PRD Word + markdown source, 63 story folders of PNGs | Product SoT. Traceability maps to journeys; PNGs are not duplicated. |
| Partner program pages, customer deck | Marketing. |
| Task Tracker sheet, Harness Registry workbook | Living ops data; treat sheets as seed when code needs a registry. |

## Milestone files (one per phase)

| Phase | Single spec |
|---|---|
| M0 | [m0-durable-execution-foundation.md](m0-durable-execution-foundation.md) |
| M1 | [m1-vertical-slice-baseline.md](m1-vertical-slice-baseline.md) |
| M2 | [m2-element-harness-attribution.md](m2-element-harness-attribution.md) |
| M3 | [m3-packet-classification-segmentation.md](m3-packet-classification-segmentation.md) |
| M4 | [m4-adjudication-flywheel-candidates.md](m4-adjudication-flywheel-candidates.md) |
| M5 | [m5-evaluation-gates-promotion-ops.md](m5-evaluation-gates-promotion-ops.md) |

Increment filenames (`m2-table-derived-executors.md`, `m3-stage-records.md`, `m4-field-review.md`, `m5-operations.md`, and the others listed in [README.md](README.md)) were merged into those specs.

## Code that the docs must stay aligned with

| Area | Code |
|---|---|
| Durable execution | `src/idp_platform/storage/`, migrations `001`–`006` |
| Element harness | `src/idp_platform/elements/` |
| Packets / stages | `src/idp_platform/packets/`, migrations `007`–`010` |
| Review / labels / candidates | `src/idp_platform/storage/field_review_repository.py`, `dataset_repository.py`, migrations `012`–`013` |
| Promotion / freeze / audit | `src/idp_platform/api/promotion.py`, `ops.py`, `release_repository.py` |
| Studio | `src/idp_platform/api/` playground routes, static assets |
| Acceptance | `scripts/run_m0_acceptance.py` (49 tests) |

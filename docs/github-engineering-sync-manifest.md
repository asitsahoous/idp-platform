# GitHub ↔ Google Drive engineering sync manifest

**Purpose:** List which repository documents are mirrored to Drive and where stakeholders should look.

## Drive destination folder

**From the [IDP 2027 Strategy root](https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel):** start at **[POINTER — GitHub idp-platform engineering status](https://docs.google.com/document/d/11hxl5iv2ihgfLff1b2KqHSDOG36_zEPScV8ztq_gdYU/edit)** (root-level Google Doc).

**03 · IDP Agentic Harness** → subfolder **[04 · GitHub idp-platform engineering sync](https://drive.google.com/drive/folders/1566YOAiY9PAtOXmLRclCAXAF_G2Qa7FP)**  
(created 2026-11-10; indexed in [drive-index.md](drive-index.md))

## Files mirrored to Drive (Google Docs unless noted)

| Local path | Drive title | Audience |
|------------|-------------|----------|
| `docs/archive/platform-status-2026-11-10.md` | [Platform Status 2026-11-10](https://docs.google.com/document/d/17P-uiIeglrgpuVWGw3gaLxYjWCdR5Dxz9qHHd08DUNU/edit) | Leadership, PM, engineering |
| `docs/e2e-verification.md` | [E2E Verification Runbook](https://docs.google.com/document/d/1JO85n0Gqau4qGrVU96UQpNmAJcF6y_luunAdZ21qtRM/edit) | QA, developers |
| `docs/archive/drive-ux-completion-checklist.md` | [Drive UX Completion Checklist](https://docs.google.com/document/d/1ihEnIkQFKSVom_Q3BN22j0N8_Xmb0zUO8BXPub_hInQ/edit) | PM, design |
| `docs/drive-ux-screen-traceability.md` | [Drive UX Screen Traceability](https://docs.google.com/document/d/1qv185q13g_kG2WdvCa_79wbER8XSkmcTwi_bbQER1Jw/edit) | PM, design |
| `docs/drive-ux-journey-scripts.md` | [Drive UX Journey Scripts A–E](https://docs.google.com/document/d/1cwiIQ6CgGWiijRPAVLQBB-q481RC4bqB5rmyXzPAN1Y/edit) | QA, PM |
| `docs/github-engineering-sync-manifest.md` | [GitHub Engineering Sync Manifest](https://docs.google.com/document/d/1xN93Bskr2rgWomZvBzFP_dfrTuM69Nzmm6NGXUTi3xA/edit) | Engineering leads |
| `CURSOR_HANDOFF.md` | [Coding Agent Handoff](https://docs.google.com/document/d/1VT1NpKy4Dxn0WOL1eV8kOTBayRBpcAvUGKDKbdhHPAk/edit) | Cursor / Codex agents |
| `docs/learning-loop.md` (+ HTML/Word exports) | [Continual Learning, Dataset Augmentation & Promotion Guide](https://docs.google.com/document/d/1u5YjtW_68abVa06mUp3vVld2r-mHtzbRqcGk_ZhqWD4/edit) | Engineers, reviewers |

Also derived in-repo (not necessarily re-uploaded as Google Docs): [drive-derived.md](drive-derived.md), [standing-contracts.md](standing-contracts.md), [evaluation-scorecard.md](evaluation-scorecard.md), one milestone spec each for M0–M5.

## Source-of-truth hierarchy

1. **Runtime behavior:** GitHub `main` (`asitsahoous/idp-platform`)
2. **Product screens / PRD:** Drive **08 · PRD Story Screens** + **09 · Playground**
3. **Harness architecture:** Drive **03 · Harness** Word/PDF briefs + repo `docs/architecture.md`
4. **Status snapshots:** This manifest + dated `docs/archive/platform-status-YYYY-MM-DD.md` (Drive copy may lag GitHub)

## Update procedure

1. Land changes on `main` with conventional commits.
2. Refresh local status doc (or append dated `platform-status-*.md`).
3. Re-upload affected files to Drive folder **04 · GitHub idp-platform engineering sync**.
4. Add one line to `BUILD_LOG.md` with Drive folder link and date.

## Not mirrored (stay in repo only)

- `samples/` binaries, `tests/`, lockfiles, `.cursor/` boot scripts  
- Large Architecture v3 and Implementation Blueprint markdown — stay on Drive; extracts are `docs/architecture.md` and the M0–M5 specs  
- Strategy, interviews, competitive decks, partner HTML, story-screen PNG trees  
- Secrets and env templates

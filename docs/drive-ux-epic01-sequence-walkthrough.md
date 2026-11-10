# Epic 01 — text walkthrough (maps to Drive `sequence.md`)

Use with **Review** (`#/review`) and **Jobs** extract lens. Drive folders hold PNGs + `acceptance_map.csv`; this text is the Studio replay script.

## Story 1.1 — Source beside region

1. Open a run with extraction on `#/jobs/{id}?lens=extract`.
2. Confirm left **Source document** overlays align with rows in **Extracted fields**.
3. Select a field in review panel → **Jump to box** syncs page/overlay.

## Story 1.2 — Reason codes

1. **Review** queue shows reason chips on waiting runs.
2. In workspace, edit a value → reason block appears; suggestion from API.

## Story 1.3 — Adjudication

1. Record conflicting reviewer decisions on same occurrence (fixture tenant).
2. Workspace shows conflict table; no overwrite control.

## Story 1.6–1.8 — Receipt and exceptions

1. **Accept** or **Record decision** after edit.
2. **Decision receipt** panel shows action, reason, reviewer, region.
3. Exception actions (MISSING, etc.) follow reason-required flow.

**Video:** optional product recording; engineering sign-off uses this script + `m0-acceptance`.

# Drive UX — journey scripts (manual acceptance)

Run against local Studio (`/playground`) with `IDP` acceptance stack or dev compose. Bearer from **Mint dev token** when enabled.

## Journey A — First five minutes

1. Open `/playground`, mint or paste JWT.
2. **Process** (`#/process`): confirm warn banner, How it works, 2-column grid.
3. Click **Try extract sample** (or commercial_invoice quick run).
4. Land on `#/jobs/{run_id}?lens=extract`: source pane + fields table + review panel.
5. **Integrate**: open API Integration, confirm poll path uses same `run_id`.
6. Pass if no dead ends and no promote/keys/credits controls.

## Journey B — Own file

1. **Process** → drop PDF on Run intake (default, no type picker).
2. Wait for Jobs canvas; confirm stage bar and honest classify/extract states.
3. If review required, row appears under **Review**.

## Journey C — Split / packet

1. **Playground** → **Split** → **Try sample** `mixed_lc`.
2. Open parent run → segment cards → child run.
3. **Packets** → list or attach; run comparisons on LC packet when present.

## Journey D — Unknown / review

1. Upload low-signal file via intake.
2. Classify lens shows Non-Identified / UNKNOWN path.
3. **Review** queue KPIs; open workspace; reason required on edit.

## Journey E — Invoice fixture

1. **Playground** → **Extract** → `commercial_invoice` sample **or** Process samples row.
2. **Configuration** tab on run canvas: pins visible.
3. **Evaluate** / **Govern**: read-only tiles load without mutation buttons.

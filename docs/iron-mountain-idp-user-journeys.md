# User journeys — Studio product and Playground lab

Studio hash routes use `#/process`, `#/jobs/{id}?lens=`, etc. Scripts: [drive-ux-journey-scripts.md](drive-ux-journey-scripts.md).

## A — Product first five minutes

`#/process` → How it works → Run intake or **Try extract sample** → `#/jobs/{id}?lens=extract` → `#/integrate` API poll. Optional: Classify lens → `#/types`.

## B — Own file, no type picker

`#/process` → drop PDF on Run intake → `#/jobs/...` → modeled Extract or Classify + `#/review`.

## C — Split / mixed packet

`#/playground/split` → Try sample `mixed_lc` → parent SEGMENT_FAN_OUT → child `#/jobs/{child}` → `#/packets`.

## D — Unknown / review

Intake low-evidence file → `#/jobs/...?lens=classify` UNKNOWN → honest empty extract → `#/review`.

## E — Invoice fixture

`#/playground/extract` → `commercial_invoice` **or** Process samples → pins on run **Configuration** tab.

## F — Types

Classify result → `#/types` → modeled fields → extract sample if fixture.

## G — Recover from Jobs

`#/jobs` → filter Failed / Needs review → same `#/jobs/{id}` canvas. No delete.

## H — Lab Parse then Extract (same run)

`#/playground/parse` → Try sample → `lens=parse` → switch Extract on **this** run (no new submit).

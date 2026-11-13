# READ FIRST: Three pillars mapped to the 2027 execution plan

**Updated:** 13 November 2026 **Status:** Canonical front door for strategy in this folder. The longer Drive documents stay; they are the detailed plan, not a second competing strategy.

The executive frame is **Adoption / IP / Trust**. Goal: **one measurable win in each pillar by December 2026**.

The October strategy thesis (*Own the Error Budget*) and the *Strategy and Execution* PRD remain the how: north star (cost per accepted page, review included), H1 engineering sequencing, 12 epics, and non-goals (no foundation-model training, no native pixel forensics, no exception-rate SLA before a baseline).

This page is the map between those two layers. Use it when the decks appear to disagree.

## How to read the folder

1. **This document** — the map.
2. [IDP Strategic Pillars](https://docs.google.com/presentation/d/1_TggX_BDprXBSalGEMXKCpZhAH4r5oK0g1MPmp99ZN0/edit) — the executive deck (same content as the PDF circulated 12 November 2026).
3. [Cover notes for strategy decks](https://docs.google.com/document/d/15L6B6fiBs_sLr4cIx-jNEodjRc3odREGTtFG82U8fs0/edit) — title-slide stickers for the decks this connector cannot rewrite.
4. [Own the Error Budget (three-pillar frame)](https://docs.google.com/document/d/1-OeOUaexfMk4G7xzJGav9KnDceiFaA-8nvLF-2hM5u8/edit) — **current written thesis** (Adoption / IP / Trust baked in). October original kept as archive: [Own the Error Budget](https://docs.google.com/document/d/1fcaiI7okz_Wyq2eda5fO89j0mov4qjE00X9Wz3LtpaI/edit).
5. [Strategy and Execution (three-pillar frame)](https://docs.google.com/document/d/1O6RaOY57y4ehm3NZg-PaUBM_i0kegDTElORvIdWLYdE/edit) — **current written PRD**. October original kept as archive: [Strategy and Execution](https://docs.google.com/document/d/1wLaRq1v6MkbAcCh0ND1DlHkzGad2p-AQbni6GXwr8b4/edit).
6. [IDP 2027 Strategy Deck](https://docs.google.com/presentation/d/1s9uNUF13WdY23s10nvJpCslxxUyL-Cnb/edit) — 15-slide version of the thesis. Keep it; add the title-slide note in the cover notes.

Do **not** treat [IDP Strategy: The Three Strategic Pillars](https://docs.google.com/presentation/d/1gojLEVN4VsW0BM3aAd-EsCE6oW_iunKwV6577aI8B1Q/edit) (Sima Zarei, Q4 2026, "by November end") as current. It is the earlier draft of the same idea.

GitHub mapping for the platform repo: `docs/idp-portfolio-strategy.md` on `asitsahoous/idp-platform`.

The originals cannot be overwritten from this connector (Drive `drive.file` grant: write only files this app created or the user opened with it). The two "three-pillar frame" Docs are the writable current editions. Please open the originals once in Google Drive with this app if you want comments on the October files themselves.

## Map: old pillars → new pillars

| Executive pillar (use this) | What it means | Where the October thesis still lives |
| :---- | :---- | :---- |
| **01 Adoption** — make IDP easier to implement and scale | Internal enterprise (Amudha / Rajesh), design-partner FDEs, Studio / API / SI sandbox, agents as first-class consumers, PLG | Outcome pricing and SI terms (old Pillar 3); API as distribution surface (old Enabler 1) |
| **02 IP** — industry-specific solutions with measurable value | Tax GTM pack, Trade Finance product-build pack, continuous learning | Closed loop (old Pillar 1); vertical selection as a gate (old Enabler 2) |
| **03 Trust** — results that are reliable and verifiable | Operational trust (audit, provenance, HITL, credentials, Trust Package evidence), forensic trust (partners), sector trust (UCP 600 / ISBP / ICC in the TF pack) | Governed records / reproducibility (old Pillar 2); integrity layer + forensics bake-off (old gate, not a fourth pillar) |

North star is unchanged: **cost per accepted page, review included**. Every pillar still serves that number.

## Conflicts, resolved

These are the places the October documents and the November pillars deck disagreed. Treat the resolutions below as current.

### 1. Verticals: not three full product lines in parallel

The October plan said: do not launch three verticals in parallel; pick one workflow from baseline data. November 4: Trade Finance first for the proprietary rule layer; Tax and Claims follow that baseline.

**Resolution:** The pillars deck names two *motions*, not two equal product builds.

- **Tax package** is **GTM validation**: reuse proven IRS capabilities, find personas, package what already works. It is not a new harness build in `idp-platform`.
- **Trade Finance package** is **product-build validation**: specialized IDP harness, golden datasets, UCP/ISBP packet checks, FS appetite. This is what `idp-platform` proves.
- **Claims** stays sequenced behind the Trade Finance baseline. It is not a 2026 December win.

That keeps the November 4 sequencing decision and still matches the deck.

### 2. Developer / PLG motion: Adoption now includes it

The October thesis listed "no developer-acquisition motion" as a non-goal, then struck it through when the IDP lead made Studio / API self-serve an epic.

**Resolution:** Developer and SI enablement (Studio, API, SI sandbox, agents as consumers) is an **Adoption** workstream. The governed contract (HITL by consequence class, outcome pricing, SLAs, custom retention) remains **enterprise / signed-contract only**. A self-serve run still must not present itself as governed. The skipped item is *public developer land as a product line*, not *API and Studio as distribution*.

### 3. Trust is a pillar; forensics is still not a native engine

The October plan demoted forensics to a bake-off gate. The pillars deck puts Trust on the same rank as Adoption and IP, and names an IDP Trust Package.

**Resolution:**

- **Operational trust** = the governed-records work already in the PRD (pins, hashes, provenance, HITL tracking). The Trust Package is the *bundled evidence SKU* that ships with extraction, not a rewrite of that work.
- **Sector trust** = versioned rule packs inside verticals. First example: UCP 600 / ISBP / ICC checks on the Trade Finance LC packet.
- **Forensic trust** = white-labeled partners (Resistant AI, Socure, bake-off). Still **no native pixel forensics engine**. A partner score can only flag a review item; it cannot change acceptance.

### 4. Timing: December executive wins vs H1 engineering plan

**Resolution:** December 2026 is the executive scoreboard (one evidenceable win per pillar). H1 2027 in the execution document remains the engineering sequence for the remaining epics (router promotion, outcome-priced contract, SI lighthouse). Do not slip the December wins because H1 is longer.

Suggested December evidence (adjust owners as needed):

| Pillar | Measurable win |
| :---- | :---- |
| Adoption | Two internal enterprise implementations in flight with the implementation team, **or** a design-partner use case run through Studio/API that is not scan-and-manage. |
| IP | Trade Finance package: extract the modeled types, run cited UCP/ISBP checks, publish a held-out score. Plus a closed learning path: correction → golden snapshot → eval → dual-admin promotion (no silent runtime mutation). Tax GTM: at least one persona / reusable packaging conversation using the IRS capability, not a new TF-scale harness. |
| Trust | Operational: a Trust Package evidence export (pins, hashes, HITL, decision trace) on a real TF run. Sector: UCP/ISBP checks on an LC packet. Forensic: bake-off criteria written; no native engine. |

## What `idp-platform` owns

This GitHub project is the **IP** proving ground only:

- Verticalized IDP: Trade Finance product-build.
- Continual learning loop: M1 evidence through M5 gated promotion.

Studio and APIs in that repo are **enablers** for Adoption. They are not the Adoption GTM program. M0 audit logs are **enablers** for operational trust. They are not the Trust Package SKU by themselves.

## Non-goals that still stand

From the October thesis, still true after the remapping:

1. Do not train a parsing foundation model in 2027.
2. Do not publish customer corpora without legal, security, and customer approval.
3. Do not build pixel-level forensics in-house.
4. Do not ship the review queue before a baseline and a router; the queue floods and you cannot show it helped.
5. Do not promise exception-rate SLAs before a baseline exists.
6. Do not build a proprietary parser; extend Docling for scan-heavy content.
7. Do not put a competitor model in the parsing path.

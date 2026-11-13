# IDP portfolio strategy and this repository

The IDP portfolio strategy is the three strategic pillars (Adoption, IP, Trust) with an executive goal of **one measurable win in each pillar**. This repository does **not** implement the whole portfolio. It is the proving project for two items under **Pillar 2 · IP**:

1. **Verticalized IDP** — industry-specific packages with measurable extraction and decision value.
2. **Continual learning loop** — feedback, golden datasets, benchmarking, and governed improvement.

Walkthrough of the loop as implemented: [`learning-loop.md`](learning-loop.md). Trade Finance shippable bundle: [`trade-finance-idp-package.md`](trade-finance-idp-package.md).

## Portfolio map

| Pillar | Portfolio intent | This repo |
|---|---|---|
| **01 Adoption** | Make IDP easier to implement and scale (enterprise implementations, design partners, Studio/API/SI PLG, agents as first-class consumers). | Studio `/playground`, APIs, and agent-shaped manifests exist as **enablers**. They are not the Adoption GTM program. |
| **02 IP** | Turn proven IDP into market opportunities: Tax GTM pack, Trade Finance product-build pack, continuous learning. | **In scope.** Trade Finance is the vertical product-build path. Continual learning is M1 evidence through M5 promotion. |
| **03 Trust** | Operational, forensic, and sector trust so results are reliable and verifiable. | Sector checks that belong **inside** a vertical pack (UCP 600 / ISBP on LC packets) are in this repo. A standalone Trust Package, forensic authenticity, and fraud-partner productization are **not** this project's charter. |

## This project's focus: verticalized IDP

Strategy language: *build industry-specific solutions with measurable value.* Two vertical motions exist at portfolio level; only one is the product-build validation in this codebase.

### Trade Finance package — product-build validation (this repo)

Develop and validate a specialized IDP harness and pipeline to test differentiation and FS appetite.

| Strategy bullet | Where it lives here |
|---|---|
| Domain-specific IDP | Versioned type packs under `src/idp_platform/domains/trade_finance/` (bill of lading, commercial invoice, packing list, certificate of origin, insurance document, documentary credit) plus the `trade_finance_idp` v1 package manifest. |
| Specialized harness / pipeline | Shared eight-element harness (M2) + packet classify/split/completeness (M3) + LC packet graph. Type-specific rules stay in packs, not in shared runtime. |
| Golden datasets | Type fixtures, `samples/trade_finance/` corpus, evaluation manifests. |
| Agentic evaluation | Named LangGraph nodes and pinned execution context; agents consume typed manifests rather than free-running planners. |
| Performance benchmarking | Field correctness, grounding, completeness, and downstream decision scored separately (`idp fixture-score`, evaluation gates). |
| Customer / FS validation | Repeatable local Studio and API path for the LC packet; commercial demand validation is outside the repo. |

**Sector trust that ships with the vertical (not a separate Trust product):** seven executable UCP/ISBP LC checks in `ucp_isbp_lc_v1`. That is the strategy example of industry-specific validation (UCP 600, ISBP, ICC) attached to the Trade Finance package.

### Tax package — vertical GTM validation (not this repo)

Portfolio intent: reuse proven IRS capabilities, benchmark, identify personas, and package for repeatable commercial use. There is **no Tax / IRS domain pack** in this repository. Do not grow a tax vertical here unless a later charter says so.

### Adjacent packs (not the IP win)

Insurance `certificate_of_insurance` and healthcare `claim_scrub_v1` exist as reuse proofs of the sector-neutral runtime. They are not the Trade Finance product-build win.

## This project's focus: continual learning loop

Strategy language: *improve accuracy and efficiency through feedback, golden datasets, and benchmarking.* The runtime never self-modifies. The learning plane proposes; promotion is gated.

| Strategy bullet | Where it lives here |
|---|---|
| Feedback loops / validated corrections | M1 append-only `learning-evidence`; M4 field review, adjudication, consent, provenance. |
| Golden / trusted reference data | Adjudicated labels → dataset snapshots; held-out corpora (`samples/continual_learning/`, type fixtures). |
| Ongoing / performance benchmarking | M5 held-out evaluation runner; separate quality dimensions; ECE/calibration gates for model-backed candidates. |
| Continuous improvement | Candidates remain drafts until dual-admin approval, canary, and rollback/freeze controls (`m5-evaluation-gates-promotion-ops.md`). |

Scripted loop measurement: `uv run python scripts/run_continual_learning_eval.py`.

**Hard boundary:** there is no live, continuous training on production traffic. After M5, specialist model training is a later, scheduled, beat-the-baseline path only.

## Measurable wins this repo can support

Portfolio goal: one measurable win per pillar. This project can evidence the **IP** win as:

1. **Vertical product-build:** a Trade Finance IDP package that classifies the taxonomy, extracts the modeled types, and runs cited UCP/ISBP packet checks with reproducible scores.
2. **Learning loop:** a closed path from human correction → golden snapshot → held-out eval → dual-admin promotion → canary/rollback, with no silent runtime mutation.

Adoption and Trust portfolio wins (enterprise implementations, SI PLG, forensic authenticity, IDP Trust Package as a content SKU) need other programs. Do not treat Studio screens or M0 audit logs as those wins by themselves.

## Source

- Executive deck: [IDP Strategic Pillars](https://docs.google.com/presentation/d/1_TggX_BDprXBSalGEMXKCpZhAH4r5oK0g1MPmp99ZN0/edit) in Drive `01 · Strategy`.
- Mapping onto the October thesis and PRD: [READ FIRST — Three pillars mapped to the 2027 execution plan](https://docs.google.com/document/d/1QTA7TLfdpvMWKDQ8xX7HIKqfYaFS7_L6IevJDqZ62mc/edit). Decision record: [`decisions/idp-three-pillars-mapping.md`](decisions/idp-three-pillars-mapping.md).
- This page is the GitHub mapping of that frame onto `idp-platform` (IP pillar only: Trade Finance product-build + continual learning).

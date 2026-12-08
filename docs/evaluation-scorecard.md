# Four-score evaluation scorecard

**Sources:** Drive PRD story 3.2 (four separate scores, no combined score); archived proposal `docs/archive/scorecard-proposal.md`; metrics computed in `src/idp_platform/` evaluation and promotion code.

This grouping is how Evaluate and M5 gates are explained. It is **not** a single blended number. A weighted blend would let a good accuracy score hide a critical escape.

## Rule 0: no combined score

The four scores are always shown side by side, each with its own pass / inconclusive / fail reading, the evaluation manifest hash, and the held-out label-set hash.

## The four scores

| # | Score | Question | Built from (code today) | Remaining gap |
|---|---|---|---|---|
| 1 | **Extraction quality** | Are the values right and grounded? | `field_exact_match`, `evidence_element_id_agreement`, `field_completeness`, omission and fabrication counts (reported separately) | Evidence agreement is element-id agreement, not geometry/quote grounding |
| 2 | **Escape safety** | Did anything that needed a human slip through? | `critical_escape`, `exception_detection`, `downstream_decision_correct`, stratified by document type on the held-out gate | High-consequence slices still need an explicit false-accept bound before auto-accept |
| 3 | **Calibration and routing** | Can confidence be trusted to route? | ECE ≤ 0.10, samples ≥ 50, freshness ≤ 30 days; V4.2 `confidence_signals`, `confidence_engine` (Platt/Beta/Isotonic + exact Clopper–Pearson), and `idp.score-artifact/1` (`SHADOW_ONLY`) | Production auto-accept remains gated on disjoint CERT sign-off |
| 4 | **Economics** | What does an accepted page cost? | `fully_loaded_cost_per_accepted_page` over accepted pages only | Needs real reviewer rate, minutes, and overhead; no invented defaults |

## Reading rules

- Score 2 is a veto: any stratum with an escape is FAIL regardless of the other three.
- A stratum below the minimum held-out label count is INCONCLUSIVE and the incumbent stays (`IDP_HELDOUT_MIN_PER_TYPE`, default 3 in code; Drive statistical notes ask for sufficiency without naming this constant).
- Score 3 applies to model-backed routes; stale, missing, or mismatched calibration means `REVIEW_REQUIRED`.
- Score 4 is informational until cost inputs are supplied; it never gates by itself.
- Omission (expected value, none produced) and fabrication (no expected value, one produced) are never merged into one error rate.

Hosted models are not approved. Model-backed numbers refer to local Ollama and are evaluation-only.

Promotion gates that implement scores 2 and 3: [m5-evaluation-gates-promotion-ops.md](m5-evaluation-gates-promotion-ops.md).

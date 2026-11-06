# Evaluation scorecard proposal (for sign-off)

Status: **PROPOSAL.** Nothing here is wired as a gate or a combined number. The repo reports separate metrics; this
document proposes how to group them into four scores. Sources: the Drive survey notes (stat-gate, calibration,
tripwire and cost items), the playground UI gap list (item 12: four separate scores, no combined score, omission and
fabrication separate, manifest hash shown) and the metrics the code already computes.

## Rule 0: no combined score
A weighted blend would let a good accuracy number hide a critical escape. The four scores are always shown side by
side, each with its own pass/inconclusive/fail reading, the evaluation manifest hash, and the held-out label-set hash.

## The four scores

| # | Score | Question it answers | Built from (exists today) | Gap |
|---|---|---|---|---|
| 1 | **Extraction quality** | Are the values right and grounded? | `field_exact_match`, `evidence_element_id_agreement`, `field_completeness`, and now `omission` / `fabrication` counts (reported separately) | Evidence agreement is element-id agreement only, not geometry/quote grounding. |
| 2 | **Escape safety** | Did anything that needed a human slip through? | `critical_escape`, `exception_detection` (missed / spurious), `downstream_decision_correct`, all stratified by document type in the held-out gate | Needs a false-accept bound for high-consequence slices before auto-accept can be enabled there. |
| 3 | **Calibration and routing** | Can its confidence be trusted to route? | Server-computed calibration report: ECE (limit 0.10), sample count (min 50), status, freshness (max 30 days); share routed to review | Per type+element pooling is not built; reports are per model reference. |
| 4 | **Economics** | What does an accepted page cost? | `fully_loaded_cost_per_accepted_page` (model + compute + reviewer labor + overhead, over accepted pages only), model latency and tokens from attempts | Needs real reviewer rate, review minutes and overhead allocation; no defaults are invented. |

## Reading rules (proposed)
- Score 2 is a veto: any stratum with an escape is FAIL regardless of the other three.
- A stratum below the minimum held-out label count is INCONCLUSIVE and the incumbent stays (default 3 per type; tunable by `IDP_HELDOUT_MIN_PER_TYPE`; the Drive notes ask for statistical sufficiency but give no number).
- Score 3 is only needed for model-backed routes; stale, missing or mismatched calibration means REVIEW_REQUIRED.
- Score 4 is informational until the inputs are supplied; it never gates by itself.
- Omission (expected value, none produced) and fabrication (no expected value, one produced) are never merged into one error rate.

## Questions for sign-off
1. Are these four groupings the right ones, or should "grounding" be its own score instead of part of 1?
2. Calibration thresholds: ECE <= 0.10, >= 50 samples, 30-day freshness are engineering placeholders. Approve or replace.
3. Minimum held-out labels per document type (placeholder 3) and the Drive 200-packages-or-3-days canary floor.
4. Who owns the reviewer hourly rate and overhead allocation inputs for score 4?
5. Do high-consequence slices get a separate false-accept bound before any auto-accept?

Hosted models are not approved; every model-backed number above refers to local Ollama and is evaluation-only.

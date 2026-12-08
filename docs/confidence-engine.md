# Confidence Engine (V4.2)

This document describes the V4.2 Confidence Engine implemented in `src/idp_platform/evaluation/` and `src/idp_platform/runtime/packet_stages.py`, along with the null-retry confidence-binding fix in `src/idp_platform/providers/domain_harness.py`.

## Modules

| Module | Responsibility |
|---|---|
| `src/idp_platform/evaluation/confidence_signals.py` | Immutable `Candidate` SHA-256 digest binding, provider-neutral `token_signals(logprobs)`, `verify_quote`, `normalize_value`, `field_correct`, `class_correct`, `agreement`, `attach_score`, and `score_matches`. |
| `src/idp_platform/evaluation/confidence_engine.py` | Pure-Python L2-regularized `LogisticEstimator`, monotone `ScalarCalibrator` (`identity`, `platt` with $a \ge 0$, `beta` with $a,b \ge 0$, `isotonic` via PAVA), exact one-sided `clopper_pearson_upper(k, n, alpha)`, `choose_threshold`, `evaluate_policy`, `Certificate`, and fail-closed `certify_decision`. |
| `src/idp_platform/evaluation/score_artifact.py` | Portable, non-pickle `idp.score-artifact/1` JSON export (`export_score_artifact`) and out-of-band digest-verified shadow scoring (`score_artifact`, always returning `disposition: "SHADOW_ONLY"`). |
| `src/idp_platform/runtime/packet_stages.py` | `evaluate_packet_split_gates` enforcing `P0-04A` all-or-review hard packet zero-gates (contiguous 1..N coverage, internal sequence continuity, declared page-count consistency, single-claimant coherence). |
| `src/idp_platform/providers/domain_harness.py` | Preserves attempt 1's confidence when a retry returns `normalized_value=None` and falls back to the prior accepted value, preventing mismatched confidence binding. |

## Core Contracts

1. **No invented signals:** `token_signals(None)` returns `None` when a provider does not emit aligned log-probabilities; invalid, empty, non-finite, or positive log-probabilities raise `ValueError`.
2. **Immutable candidate binding:** Every score record is bound to `Candidate.digest()` (SHA-256 over `document_id`, `source_sha256`, `prediction_id`, `route`, `field`, `value`, `state`, `evidence_start`, `evidence_end`, `quote`, `model_version`, `prompt_version`, `attempt`). Any mutation invalidates `score_matches`.
3. **Exact Clopper–Pearson certification:** Acceptance thresholds are certified using `clopper_pearson_upper(k, n, alpha) <= epsilon` on disjoint calibration/certification splits. Zero-sample and all-error edge cases return `1.0`.
4. **Fail-closed runtime policy (`certify_decision`):** Returns `AUTO_ACCEPTED` only when kill switch is off, certificate scope/version/enabled match, timestamps are timezone-aware and unexpired, `upper_risk <= epsilon`, all `required_gates` are `True`, and `score >= certificate.threshold`. Everything else returns `REVIEW`.
5. **Shadow-only portable artifacts:** `idp.score-artifact/1` artifacts are JSON-only (no pickle), verified against an out-of-band `trusted_digest`, and always emit `disposition: "SHADOW_ONLY"`.
6. **Packet splitting hard zero-gates (`P0-04A`):** `evaluate_packet_split_gates` returns `SPLIT_PACKET` only when all pages are contiguously covered without duplicates, declared page counts match segment lengths, and claimant IDs are coherent within each segment; otherwise it fails closed to `REVIEW_REQUIRED`.

## Tests

Run the Confidence Engine and calibration test suite:

```bash
PYTHONPATH=src python3 -m unittest tests/test_confidence_engine.py tests/test_calibration_and_cost.py -v
```

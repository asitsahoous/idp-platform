"""Tests for V4.2 Confidence Engine signals, calibration, certification, and P0-04A split gates."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import hashlib
import math
import unittest

from idp_platform.evaluation.confidence_engine import (
    Certificate,
    LogisticEstimator,
    ScalarCalibrator,
    calibration_metrics,
    certify_decision,
    choose_threshold,
    clopper_pearson_upper,
    evaluate_policy,
)
from idp_platform.evaluation.confidence_signals import (
    Candidate,
    agreement,
    attach_score,
    class_correct,
    field_correct,
    score_matches,
    token_signals,
    verify_quote,
)
from idp_platform.evaluation.score_artifact import export_score_artifact, score_artifact
from idp_platform.runtime.packet_stages import evaluate_packet_split_gates


def _sample_candidate(value: str = "1250.00", attempt: int = 1) -> tuple[Candidate, str]:
    source = "Invoice Total: 1250.00 USD"
    sha = hashlib.sha256(source.encode("utf-8")).hexdigest()
    start = source.index("1250.00")
    cand = Candidate(
        document_id="doc-001",
        source_sha256=sha,
        prediction_id="pred-001",
        route="commercial_invoice",
        field="invoice_total",
        value=value,
        state="VALUE",
        evidence_start=start,
        evidence_end=start + len("1250.00"),
        quote="1250.00",
        model_version="qwen2.5:7b",
        prompt_version="v1",
        attempt=attempt,
    )
    return cand, source


class ConfidenceSignalsTests(unittest.TestCase):
    def test_candidate_digest_binding_and_tamper_detection(self) -> None:
        cand1, source = _sample_candidate("1250.00", attempt=1)
        cand2, _ = _sample_candidate("1250.00", attempt=2)
        self.assertNotEqual(cand1.digest(), cand2.digest())
        self.assertTrue(verify_quote(cand1, source))
        self.assertFalse(verify_quote(cand1, source + " "))

        record = attach_score(cand1, 0.96)
        self.assertTrue(score_matches(cand1, record))
        self.assertFalse(score_matches(cand2, record))
        self.assertFalse(score_matches(cand1, {"candidate_digest": cand1.digest(), "probability": True}))

    def test_token_signals_validation(self) -> None:
        self.assertIsNone(token_signals(None))
        sig = token_signals([-0.1, -0.2, -0.3])
        assert sig is not None
        self.assertEqual(sig["token_count"], 3)
        self.assertAlmostEqual(sig["token_geomean"], math.exp(-0.2), places=6)
        self.assertAlmostEqual(sig["token_min"], math.exp(-0.3), places=6)

        with self.assertRaises(ValueError):
            token_signals([])
        with self.assertRaises(ValueError):
            token_signals([0.1])
        with self.assertRaises(ValueError):
            token_signals([float("nan")])

    def test_field_class_correct_and_agreement(self) -> None:
        cand, _ = _sample_candidate("1250.00")
        self.assertTrue(field_correct(cand, "PRESENT", "1250", "commercial_invoice", "amount"))
        self.assertFalse(field_correct(cand, "NOT_PRESENT", None, "commercial_invoice", "amount"))
        self.assertAlmostEqual(agreement(cand, ["1250", "1250.00", "999.00"], "amount") or 0.0, 2 / 3)

        cls_cand = Candidate(
            document_id="doc-001",
            source_sha256="abc",
            prediction_id="p-cls",
            route="commercial_invoice",
            field=None,
            value="commercial_invoice",
            state="CLASS",
            evidence_start=None,
            evidence_end=None,
            quote=None,
            model_version="m1",
            prompt_version="p1",
            attempt=1,
        )
        self.assertTrue(class_correct(cls_cand, "commercial_invoice", ("commercial_invoice", "bill_of_lading")))
        self.assertFalse(class_correct(cls_cand, "bill_of_lading", ("commercial_invoice", "bill_of_lading")))


class ConfidenceEngineCertificationTests(unittest.TestCase):
    def test_clopper_pearson_exact_bounds(self) -> None:
        self.assertEqual(clopper_pearson_upper(0, 0, 0.05), 1.0)
        self.assertEqual(clopper_pearson_upper(5, 5, 0.05), 1.0)
        # Exact sample size floor for alpha=0.05/51, epsilon=0.01 at k=0: n=689 fails, n=690 passes
        alpha = 0.05 / 51
        self.assertGreater(clopper_pearson_upper(0, 689, alpha), 0.01)
        self.assertLessEqual(clopper_pearson_upper(0, 690, alpha), 0.01)
        # k > 0 sanity check
        u = clopper_pearson_upper(2, 100, 0.05)
        self.assertGreater(u, 0.05)
        self.assertLess(u, 0.07)

    def test_logistic_calibrator_threshold_and_artifact_shadow_only(self) -> None:
        X = [[0.95, 1.0] if i % 4 != 0 else [0.15, 0.0] for i in range(120)]
        y = [1 if i % 4 != 0 else 0 for i in range(120)]
        model = LogisticEstimator(l2=1e-2, max_iter=300).fit(X, y)
        raw_p = model.predict_proba(X)
        m = calibration_metrics(y, raw_p)
        self.assertEqual(m["n"], 120)
        self.assertGreater(m["accuracy"], 0.7)

        for kind in ("identity", "platt", "beta", "isotonic"):
            cal = ScalarCalibrator(kind).fit(raw_p, y)
            cal_p = cal.predict(raw_p)
            self.assertEqual(len(cal_p), len(y))
            self.assertTrue(all(0.0 < v < 1.0 for v in cal_p))

        # Threshold tuning + evaluation on clean high-confidence set
        p_eval = [0.99] * 400 + [0.40] * 50
        y_eval = [1] * 400 + [0] * 50
        gate_eval = [True] * 450
        t = choose_threshold(p_eval, y_eval, gate_eval, epsilon=0.01, alpha=0.05)
        self.assertIsNotNone(t)
        summary, _ = evaluate_policy(p_eval, y_eval, gate_eval, t, alpha=0.05)
        self.assertEqual(summary["errors"], 0)
        self.assertLessEqual(summary["upper"], 0.01)

        # Portable score artifact (idp.score-artifact/1)
        cand, _ = _sample_candidate("1250.00")
        scope = "commercial_invoice|invoice_total"
        # Fit model with feature + 1 scope one-hot
        X_scoped = [[row[0], row[1], 1.0] for row in X]
        scoped_model = LogisticEstimator().fit(X_scoped, y)
        platt = ScalarCalibrator("platt").fit(scoped_model.predict_proba(X_scoped), y)
        art = export_score_artifact(
            scoped_model,
            platt,
            "learned:platt",
            ["token_geomean", "agreement"],
            [scope],
            {scope: {"threshold": t}},
        )
        scored = score_artifact(
            art,
            art["sha256"],
            scope,
            {"token_geomean": 0.95, "agreement": 1.0},
            cand,
        )
        self.assertEqual(scored["disposition"], "SHADOW_ONLY")
        self.assertTrue(score_matches(cand, scored))

        with self.assertRaises(ValueError):
            score_artifact(art, "bad-digest", scope, {"token_geomean": 0.95, "agreement": 1.0}, cand)
        with self.assertRaises(ValueError):
            score_artifact(art, art["sha256"], scope, {"token_geomean": True, "agreement": 1.0}, cand)

    def test_certify_decision_fail_closed(self) -> None:
        now = datetime.now(UTC)
        cert = Certificate(
            scope="commercial_invoice|invoice_total",
            version="v1",
            threshold=0.95,
            upper_risk=0.008,
            epsilon=0.01,
            expires_at=now + timedelta(days=7),
            enabled=True,
        )
        gates = {"grounded": True, "format_valid": True}
        req = ("grounded", "format_valid")
        self.assertEqual(
            certify_decision(score=0.97, scope=cert.scope, version="v1", certificate=cert, gates=gates, required_gates=req, now=now),
            "AUTO_ACCEPTED",
        )
        # Kill switch, expired, missing gate, upper_risk > epsilon, bool score all fail closed
        self.assertEqual(
            certify_decision(score=0.97, scope=cert.scope, version="v1", certificate=cert, gates=gates, required_gates=req, now=now, kill_switch=True),
            "REVIEW",
        )
        self.assertEqual(
            certify_decision(score=0.97, scope=cert.scope, version="v1", certificate=cert, gates={"grounded": True}, required_gates=req, now=now),
            "REVIEW",
        )
        self.assertEqual(
            certify_decision(score=True, scope=cert.scope, version="v1", certificate=cert, gates=gates, required_gates=req, now=now),
            "REVIEW",
        )
        expired = Certificate(
            scope=cert.scope, version="v1", threshold=0.95, upper_risk=0.008, epsilon=0.01,
            expires_at=now - timedelta(seconds=1), enabled=True,
        )
        self.assertEqual(
            certify_decision(score=0.97, scope=cert.scope, version="v1", certificate=expired, gates=gates, required_gates=req, now=now),
            "REVIEW",
        )


class PacketSplitHardZeroGatesTests(unittest.TestCase):
    def test_p0_04a_split_gates_pass_and_fail_closed(self) -> None:
        segs = [
            {"document_type_id": "commercial_invoice", "pages": [1, 2]},
            {"document_type_id": "bill_of_lading", "pages": [3, 4]},
        ]
        ok = evaluate_packet_split_gates(
            [1, 2, 3, 4],
            segs,
            declared_page_counts={1: 2, 3: 2},
            claimant_ids={1: "CLM-1", 2: "CLM-1", 3: "CLM-2", 4: "CLM-2"},
        )
        self.assertTrue(ok["passed"])
        self.assertEqual(ok["disposition"], "SPLIT_PACKET")

        # Missing page 4
        missing = evaluate_packet_split_gates([1, 2, 3, 4], [{"document_type_id": "a", "pages": [1, 2, 3]}])
        self.assertFalse(missing["passed"])
        self.assertEqual(missing["disposition"], "REVIEW_REQUIRED")
        self.assertIn("incomplete_or_extra_page_coverage", missing["failed_gates"])

        # Declared page count mismatch (fax cover says 3 pages, segment has 2)
        bad_count = evaluate_packet_split_gates([1, 2], [{"document_type_id": "a", "pages": [1, 2]}], declared_page_counts={1: 3})
        self.assertFalse(bad_count["passed"])
        self.assertIn("declared_page_count_mismatch:0", bad_count["failed_gates"])

        # Mixed claimant IDs in same segment
        mixed = evaluate_packet_split_gates(
            [1, 2],
            [{"document_type_id": "a", "pages": [1, 2]}],
            claimant_ids={1: "CLM-1", 2: "CLM-2"},
        )
        self.assertFalse(mixed["passed"])
        self.assertIn("mixed_claimant_coherence:0", mixed["failed_gates"])


if __name__ == "__main__":
    unittest.main()

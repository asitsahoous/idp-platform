from __future__ import annotations
import unittest
from datetime import UTC, datetime, timedelta
from idp_platform.evaluation.calibration import build_calibration_report, verify_calibration
from idp_platform.evaluation.cost import fully_loaded_cost_per_accepted_page
from idp_platform.evaluation.routing import route_with_calibration

def _samples(n, accuracy_gap=0.0):
    return [(0.9, (i % 10) < 9 - round(accuracy_gap * 10)) for i in range(n)]

class CalibrationAndCostTests(unittest.TestCase):
    def route(self, report, digest=None, model="ollama:m", now=None):
        return route_with_calibration(provider="ollama", model=model, calibration_digest=digest or (report or {}).get("report_sha256") or "c" * 64,
                                      confidence=0.95, calibration_report=report, now=now)

    def test_valid_report_is_the_only_way_to_leave_review(self):
        good = build_calibration_report(_samples(100), model_reference="ollama:m")
        self.assertEqual(good["status"], "VALID")
        self.assertEqual(self.route(good), "CALIBRATED_OLLAMA")
        self.assertEqual(self.route(None, digest="c" * 64), "REVIEW_REQUIRED")  # bare digest proves nothing
        self.assertEqual(self.route(good, digest="d" * 64), "REVIEW_REQUIRED")  # digest does not match the report
        self.assertEqual(self.route(good, model="ollama:other"), "REVIEW_REQUIRED")
        tampered = {**good, "ece": 0.0, "n": 999}
        self.assertEqual(verify_calibration(tampered, model_reference="ollama:m"), "calibration_digest_mismatch")
        self.assertEqual(self.route(tampered), "REVIEW_REQUIRED")

    def test_small_overconfident_and_stale_reports_fall_back_to_review(self):
        small = build_calibration_report(_samples(10), model_reference="ollama:m")
        self.assertEqual((small["status"], self.route(small)), ("INSUFFICIENT_SAMPLES", "REVIEW_REQUIRED"))
        over = build_calibration_report([(0.95, i % 2 == 0) for i in range(100)], model_reference="ollama:m")
        self.assertEqual((over["status"], self.route(over)), ("MISCALIBRATED", "REVIEW_REQUIRED"))
        old = build_calibration_report(_samples(100), model_reference="ollama:m", calibrated_at=datetime.now(UTC) - timedelta(days=45))
        self.assertEqual(verify_calibration(old, model_reference="ollama:m"), "calibration_stale")
        self.assertEqual(self.route(old), "REVIEW_REQUIRED")
        with self.assertRaises(ValueError):
            build_calibration_report([(1.5, True)], model_reference="m")

    def test_cost_per_accepted_page_includes_rejected_work_and_never_invents_inputs(self):
        full = {"pages_processed": 10, "accepted_pages": 8, "model_cost": "1.00", "compute_cost": "0.50",
                "review_minutes": 30, "reviewer_hourly_rate": "40", "overhead_allocation": "0.50"}
        result = fully_loaded_cost_per_accepted_page(full)
        self.assertEqual((result["status"], result["total_cost"], result["value"]), ("MEASURED", "22.00", "2.750000"))
        partial = dict(full); del partial["reviewer_hourly_rate"]
        self.assertEqual(fully_loaded_cost_per_accepted_page(partial)["value"], None)
        self.assertEqual(fully_loaded_cost_per_accepted_page({**full, "accepted_pages": 0})["status"], "NO_ACCEPTED_PAGES")
        self.assertEqual(fully_loaded_cost_per_accepted_page({**full, "accepted_pages": 11})["status"], "INCOMPLETE")
        self.assertIsNone(fully_loaded_cost_per_accepted_page(None)["value"])

class OmissionFabricationTests(unittest.TestCase):
    def test_omission_and_fabrication_are_reported_separately(self):
        from idp_platform.evaluation.scoring import score_manifest
        expected = {"fixture_for": "x", "document_outcome_after_first_pass": {"acceptance_state": "AUTO_ACCEPTED"}, "fields": [
            {"field_id": "a", "normalized_value": "1", "null_reason": None, "evidence_element_ids": []},
            {"field_id": "b", "normalized_value": None, "null_reason": "ABSENT", "evidence_element_ids": []}]}
        manifest = {"extraction": {"a": {"normalized_value": None, "null_reason": "X", "evidence": []},
                                   "b": {"normalized_value": "made-up", "null_reason": None, "evidence": []}},
                    "parse_element_ids": [], "acceptance_state": "AUTO_ACCEPTED", "exception_fields": []}
        metrics = score_manifest(manifest, expected)["metrics"]
        self.assertEqual((metrics["omission"]["fields"], metrics["fabrication"]["fields"]), (["a"], ["b"]))
        self.assertIsNone(metrics["fully_loaded_cost_per_accepted_page"]["value"])


if __name__ == "__main__":
    unittest.main()

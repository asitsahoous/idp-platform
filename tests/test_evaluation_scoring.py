from __future__ import annotations

import unittest

from idp_platform.evaluation.scoring import score_manifest
from idp_platform.evaluation.manifest import build_evaluation_manifest
from idp_platform.evaluation.routing import route_with_calibration
from idp_platform.evaluation.attempts import model_attempt
from idp_platform.evaluation.runner import compare_fixture_and_local
from idp_platform.providers.model_gateway import ModelResponse


class EvaluationScoringTests(unittest.TestCase):
    def test_local_attempt_telemetry_is_normalized(self) -> None:
        attempt = model_attempt(provider="ollama", model_reference="ollama:test", route="CALIBRATED_OLLAMA", latency_ms=7, usage={"prompt_eval_count": "2", "eval_count": "3"}, configuration_pin="d" * 64)
        self.assertEqual(attempt["token_estimate"], 5)
    def test_uncalibrated_ollama_fails_closed_to_review(self) -> None:
        self.assertEqual(route_with_calibration(provider="ollama", model="local", calibration_digest=None, confidence=0.99), "REVIEW_REQUIRED")
        self.assertEqual(route_with_calibration(provider="ollama", model="local", calibration_digest="c" * 64, confidence=0.99), "REVIEW_REQUIRED")  # bare digest is not calibration
    def test_evaluation_manifest_is_hash_pinned_and_deterministic(self) -> None:
        pins = {"fixture": "a" * 64}
        config = {"model": "b" * 64}
        first = build_evaluation_manifest(suite_id="held-out", fixture_hashes=pins, configuration_pins=config, route="fixture")
        self.assertEqual(first, build_evaluation_manifest(suite_id="held-out", fixture_hashes=pins, configuration_pins=config, route="fixture"))
        with self.assertRaises(ValueError):
            build_evaluation_manifest(suite_id="held-out", fixture_hashes={"fixture": "bad"}, configuration_pins=config, route="fixture")
    def test_exception_and_critical_escape_metrics_are_separate(self) -> None:
        expected = {"fixture_for": "x", "fields": [{"field_id": "required", "normalized_value": "v", "null_reason": None, "evidence_element_ids": ["e"], "disposition": "exception"}], "document_outcome_after_first_pass": {"acceptance_state": "PENDING_REVIEW"}}
        manifest = {"extraction": {"required": {"normalized_value": "v", "null_reason": None, "evidence": [{"element_id": "e"}]}}, "parse_element_ids": ["e"], "acceptance_state": "PENDING_REVIEW", "exception_fields": []}
        metrics = score_manifest(manifest, expected)["metrics"]
        self.assertEqual(metrics["exception_detection"]["missed"], ["required"])
        self.assertTrue(metrics["critical_escape"]["escaped"])

    def test_uncalibrated_local_comparison_has_no_decision_authority(self) -> None:
        captured = []

        class Gateway:
            def invoke(self, request):
                captured.append(request)
                return ModelResponse(
                    request.request_id,
                    request.model_profile,
                    {
                        "fields": {
                            "invoice_number": {
                                "normalized_value": "INV-2026-1001",
                                "evidence_element_ids": ["inv_e01"],
                            }
                        }
                    },
                    {"eval_count": "2"},
                    "ollama:test",
                )

        expected = {
            "fixture_for": "x",
            "fields": [
                {
                    "field_id": "invoice_number",
                    "normalized_value": "INV-2026-1001",
                    "null_reason": None,
                    "evidence_element_ids": ["inv_e01"],
                    "disposition": "accepted",
                }
            ],
            "document_outcome_after_first_pass": {"acceptance_state": "AUTO_ACCEPTED"},
        }
        fixture = {
            "extraction": {
                "invoice_number": {
                    "normalized_value": "INV-2026-1001",
                    "null_reason": None,
                    "evidence": [{"element_id": "inv_e01", "page": 1, "quote": "Invoice No: INV-2026-1001"}],
                }
            },
            "parse_element_ids": ["inv_e01"],
            "acceptance_state": "AUTO_ACCEPTED",
            "exception_fields": [],
        }
        result = compare_fixture_and_local(
            suite_id="held-out",
            fixture_manifest=fixture,
            expected=expected,
            configuration={"model": "local"},
            gateway=Gateway(),
        )
        self.assertEqual(result["local"]["route"], "REVIEW_REQUIRED")
        self.assertEqual(result["local"]["decision_authority"], "none")
        self.assertEqual(result["local"]["result"]["metrics"]["field_exact_match"]["rate"], 1.0)
        self.assertNotIn("expected_schema", captured[0].input)
        self.assertNotIn("fixture_manifest", captured[0].input)


if __name__ == "__main__":
    unittest.main()

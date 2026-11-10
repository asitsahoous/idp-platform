"""Prove document-type, type-cell, and element loops raise accuracy and cut cost."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.contracts.packet import StageDisposition
from idp_platform.learning.loop import ContinualLearningLoop, classify_document, extract_fields
from idp_platform.learning.overlays import REGISTRY, mine_type_markers, overlay_digest_for
from idp_platform.runtime.packet_stages import classify


class ContinualLearningLoopTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tenant = f"loop-test-{self.id().split('.')[-1]}"
        REGISTRY.reset(self.tenant)

    def tearDown(self) -> None:
        REGISTRY.reset(self.tenant)

    def test_mined_markers_are_enough_to_classify_a_novel_layout(self) -> None:
        text = (
            "warehouse receipt\nstorage ticket\nbonded warehouse\nwr no: wr-1\n"
            "depositor: acme\nbonded location: bay 1"
        )
        markers = mine_type_markers(text, competing_texts=("sales advice\ninv ref: x",))
        self.assertGreaterEqual(len(markers), 2, markers)
        result = classify(text, ("warehouse_receipt", "commercial_invoice"), extra_markers={
            "warehouse_receipt": markers,
        })
        self.assertEqual((result.disposition, result.document_type_id),
                         (StageDisposition.KNOWN, "warehouse_receipt"), result.scores)

    def test_capture_without_promote_does_not_change_runtime_accuracy(self) -> None:
        loop = ContinualLearningLoop.from_corpus(self.tenant)
        before = loop.score(0)
        captured = loop.capture_corrections()
        self.assertGreater(captured["type"], 0)
        self.assertGreater(captured["element"], 0)
        self.assertEqual(overlay_digest_for(self.tenant), "")
        after = loop.score(1)
        self.assertEqual(before.type_accuracy, after.type_accuracy)
        self.assertEqual(before.element_accuracy, after.element_accuracy)
        self.assertEqual(before.total_cost, after.total_cost)

    def test_waves_raise_accuracy_and_cut_cost(self) -> None:
        loop = ContinualLearningLoop.from_corpus(self.tenant)
        history = loop.run()
        self.assertGreaterEqual(len(history), 4, [m.as_dict() for m in history])
        baseline = history[0]
        self.assertEqual(baseline.auto_accepted, 0, baseline.as_dict())
        self.assertLess(baseline.type_accuracy, 0.2, baseline.as_dict())
        self.assertLess(baseline.element_accuracy, 0.25, baseline.as_dict())
        for previous, current in zip(history, history[1:]):
            self.assertGreaterEqual(current.type_accuracy, previous.type_accuracy, [m.as_dict() for m in history])
            self.assertGreaterEqual(current.element_accuracy, previous.element_accuracy, [m.as_dict() for m in history])
            self.assertLessEqual(current.total_cost, previous.total_cost, [m.as_dict() for m in history])
            self.assertLessEqual(current.review_minutes, previous.review_minutes, [m.as_dict() for m in history])
        latest = history[-1]
        self.assertGreater(latest.type_accuracy, baseline.type_accuracy)
        self.assertGreater(latest.element_accuracy, baseline.element_accuracy)
        self.assertLess(latest.total_cost, baseline.total_cost)
        self.assertEqual(latest.type_accuracy, 1.0, latest.as_dict())
        self.assertEqual(latest.element_accuracy, 1.0, latest.as_dict())
        self.assertEqual(latest.review_required, 0, latest.as_dict())
        self.assertGreater(latest.promoted_cell_patterns, 0)
        self.assertGreater(sum(item.promoted_type_markers for item in history), 0)
        self.assertGreater(sum(item.promoted_element_patterns for item in history), 0)

    def test_element_skill_transfers_ship_name_before_bill_of_lading_type_is_known(self) -> None:
        loop = ContinualLearningLoop.from_corpus(self.tenant)
        history = loop.run(iterations=2)
        bl = next(doc for doc in loop.split("heldout") if doc["id"] == "ob-h1")
        self.assertIsNone(classify_document(bl, self.tenant))
        extracted = extract_fields(bl, self.tenant)
        self.assertEqual(extracted.get("vessel_name"), "GREEN ISTHMUS")
        self.assertIsNone(extracted.get("port_of_loading"))
        self.assertGreater(history[2].element_accuracy, history[1].element_accuracy)

    def test_overlays_are_tenant_scoped(self) -> None:
        learned = ContinualLearningLoop.from_corpus(self.tenant)
        learned.run()
        other = f"{self.tenant}-other"
        REGISTRY.reset(other)
        stranger = ContinualLearningLoop.from_corpus(other)
        heldout = next(doc for doc in stranger.split("heldout") if doc["id"] == "wr-h1")
        self.assertIsNone(classify_document(heldout, other))
        self.assertEqual(classify_document(heldout, self.tenant), heldout["document_type_id"])
        other_fields = extract_fields(heldout, other)
        learned_fields = extract_fields(heldout, self.tenant)
        self.assertNotEqual(other_fields, learned_fields)

    def test_pinned_trade_finance_fixtures_still_classify_without_overlays(self) -> None:
        root = Path(__file__).resolve().parents[1] / "src" / "idp_platform" / "domains" / "trade_finance"
        invoice = json.loads((root / "commercial_invoice" / "v1" / "fixture_parse_artifact.json").read_text())
        from idp_platform.runtime.packet_stages import MARKERS, page_texts

        text = "\n".join(page_texts(invoice).values())
        result = classify(text, tuple(sorted(MARKERS)))
        self.assertEqual(result.document_type_id, "commercial_invoice")

    def test_routed_domain_harness_uses_promoted_overlays_at_tier0_and_skips_model_calls(self) -> None:
        from idp_platform.domains.registry import resolve_domain_binding
        from idp_platform.learning.overlays import tenant_scope
        from idp_platform.providers.domain_harness import create_domain_harness
        from idp_platform.providers.model_gateway import ModelRequest, ModelResponse

        cache_dir = Path(__file__).resolve().parents[1] / "samples" / "continual_learning" / "docling_cache"
        sa_cache = next(cache_dir.glob("heldout_sales_advice_01.*.docling.json"))
        artifact = json.loads(sa_cache.read_text(encoding="utf-8"))["parse_artifact"]
        binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")

        calls: list[ModelRequest] = []

        class _CountingGateway:
            def invoke(self, req: ModelRequest) -> ModelResponse:
                calls.append(req)
                return ModelResponse(
                    request_id=req.request_id,
                    model_profile=req.model_profile,
                    output={"normalized_value": "FALLBACK", "confidence": 0.99, "source_element_id": None, "quote": None},
                    usage={"prompt_eval_count": "10", "eval_count": "5"},
                    provider_reference="ollama:qwen3.5:4b",
                )

        # Before overlay promotion (or when only irrelevant overlays are present): all 6 fields escalate to Tier 1
        with tenant_scope(self.tenant):
            h_before = create_domain_harness(binding, model_gateway=_CountingGateway())
            h_before.extract(artifact)
        self.assertEqual(len(calls), 6)

        # Promote Wave 1 commercial_invoice cell overlays
        REGISTRY.activate_cell_patterns(self.tenant, "commercial_invoice", "invoice_number", (r"Inv\s+Ref:(.+)",))
        REGISTRY.activate_cell_patterns(self.tenant, "commercial_invoice", "beneficiary_name", (r"Vendor:(.+)",))
        REGISTRY.activate_cell_patterns(self.tenant, "commercial_invoice", "invoice_total", (r"Grand\s+Sum:(.+)",))
        REGISTRY.activate_cell_patterns(self.tenant, "commercial_invoice", "port_of_loading", (r"Load\s+Harbour:(.+)",))
        REGISTRY.activate_cell_patterns(self.tenant, "commercial_invoice", "port_of_discharge", (r"Discharge\s+Harbour:(.+)",))

        calls.clear()
        with tenant_scope(self.tenant):
            h_after = create_domain_harness(binding, model_gateway=_CountingGateway())
            ext_after = h_after.extract(artifact)
            decisions_after = h_after.routing_decisions()
        self.assertEqual(len(calls), 0)
        self.assertTrue(all(d["tier"] == 0 for d in decisions_after))
        self.assertEqual(ext_after["invoice_number"]["normalized_value"], "SA-2026-2001")
        self.assertEqual(ext_after["beneficiary_name"]["normalized_value"], "Northwind Trading Ltd")
        self.assertEqual(ext_after["invoice_total"]["normalized_value"], "5000.00")
        self.assertEqual(ext_after["port_of_loading"]["normalized_value"], "CAVAN")
        self.assertEqual(ext_after["port_of_discharge"]["normalized_value"], "SGSIN")

    def test_full_pipeline_eval_results_recorded_with_docling_qwen_and_postgres_governance(self) -> None:
        results_path = (
            Path(__file__).resolve().parents[1]
            / "samples"
            / "continual_learning"
            / "full_pipeline_eval_results.json"
        )
        self.assertTrue(results_path.is_file())
        payload = json.loads(results_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["docling_parse_telemetry"]["total_pdfs_parsed"], 26)
        self.assertEqual(len(payload["postgres_m5_governance"]), 3)
        self.assertTrue(
            all(g["final_release_state"] == "ACTIVE" and g["evaluation_outcome"] == "PASS"
                for g in payload["postgres_m5_governance"])
        )
        iters = payload["iterations"]
        self.assertEqual(len(iters), 4)
        self.assertEqual(iters[0]["measured_metrics"]["intake_type_correct"], 0)
        self.assertEqual(iters[0]["measured_metrics"]["qwen_live_http_calls"], 66)
        self.assertEqual(iters[3]["measured_metrics"]["intake_type_correct"], 12)
        self.assertEqual(iters[3]["measured_metrics"]["tier0_field_correct"], 72)
        self.assertEqual(iters[3]["measured_metrics"]["qwen_live_http_calls"], 0)
        self.assertEqual(iters[3]["measured_metrics"]["multipage_packet_segments_detected"], 3)
        self.assertEqual(iters[3]["measured_metrics"]["lc_comparison_rules_passed"], 4)


if __name__ == "__main__":
    unittest.main()

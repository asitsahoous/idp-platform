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


if __name__ == "__main__":
    unittest.main()

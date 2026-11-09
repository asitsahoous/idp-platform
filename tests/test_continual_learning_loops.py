"""Prove document-type and element continual learning raise held-out accuracy."""

from __future__ import annotations

import unittest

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

    def test_both_loops_increase_heldout_accuracy_after_promotion(self) -> None:
        loop = ContinualLearningLoop.from_corpus(self.tenant)
        history = loop.run(iterations=2)
        baseline, first, second = history
        self.assertGreater(baseline.type_total, 0)
        self.assertGreater(baseline.element_total, 0)
        self.assertLess(baseline.type_accuracy, 0.25, baseline.as_dict())
        self.assertLess(baseline.element_accuracy, 0.35, baseline.as_dict())
        self.assertGreater(first.type_accuracy, baseline.type_accuracy, [m.as_dict() for m in history])
        self.assertGreater(first.element_accuracy, baseline.element_accuracy, [m.as_dict() for m in history])
        self.assertGreaterEqual(second.type_accuracy, first.type_accuracy, [m.as_dict() for m in history])
        self.assertGreaterEqual(second.element_accuracy, first.element_accuracy, [m.as_dict() for m in history])
        self.assertEqual(second.type_accuracy, 1.0, second.as_dict())
        self.assertEqual(second.element_accuracy, 1.0, second.as_dict())

    def test_overlays_are_tenant_scoped(self) -> None:
        learned = ContinualLearningLoop.from_corpus(self.tenant)
        learned.run(iterations=1)
        other = f"{self.tenant}-other"
        REGISTRY.reset(other)
        stranger = ContinualLearningLoop.from_corpus(other)
        heldout = stranger.split("heldout")[0]
        self.assertIsNone(classify_document(heldout, other))
        self.assertEqual(classify_document(heldout, self.tenant), heldout["document_type_id"])
        other_fields = extract_fields(heldout, other)
        learned_fields = extract_fields(heldout, self.tenant)
        self.assertNotEqual(other_fields, learned_fields)

    def test_pinned_trade_finance_fixtures_still_classify_without_overlays(self) -> None:
        from pathlib import Path
        import json

        root = Path(__file__).resolve().parents[1] / "src" / "idp_platform" / "domains" / "trade_finance"
        invoice = json.loads((root / "commercial_invoice" / "v1" / "fixture_parse_artifact.json").read_text())
        from idp_platform.runtime.packet_stages import MARKERS, page_texts

        text = "\n".join(page_texts(invoice).values())
        result = classify(text, tuple(sorted(MARKERS)))
        self.assertEqual(result.document_type_id, "commercial_invoice")


if __name__ == "__main__":
    unittest.main()

"""Held-out accuracy on variant TF labels must rise after one capture/promote cycle."""
from __future__ import annotations

import unittest

from idp_platform.learning.overlays import REGISTRY
from idp_platform.learning.tf_fast_loop import TradeFinanceFastLoop


class TradeFinanceFastLoopTests(unittest.TestCase):
    def test_variant_heldout_improves_after_promote(self) -> None:
        tenant = "tf-fast-loop-test"
        REGISTRY.reset(tenant)
        loop = TradeFinanceFastLoop.from_samples(tenant)
        self.assertGreaterEqual(len(loop.split("train")), 10)
        self.assertGreaterEqual(len(loop.split("heldout")), 10)

        canonical = loop.score(-1, canonical=True)
        self.assertGreaterEqual(canonical.type_accuracy, 0.9)
        self.assertGreaterEqual(canonical.element_accuracy, 0.8)

        history = loop.run(iterations=1)
        baseline, learned = history[0], history[1]
        self.assertLess(baseline.type_accuracy, 0.5)
        self.assertLess(baseline.element_accuracy, 0.5)
        self.assertGreaterEqual(learned.type_accuracy, 0.9)
        self.assertGreaterEqual(learned.element_accuracy, 0.95)
        self.assertGreater(learned.promoted_type_markers, 0)
        self.assertGreater(learned.promoted_field_patterns, 0)
        self.assertEqual(learned.model_calls, 0)
        self.assertEqual(learned.estimated_usd, 0.0)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest

from idp_platform.api.playground_registry import build_registry_snapshot, registry_type_detail


class PlaygroundRegistryTests(unittest.TestCase):
    def test_registry_counts_taxonomy(self) -> None:
        snap = build_registry_snapshot()
        self.assertGreaterEqual(snap["type_count"], 60)
        self.assertEqual(snap["modeled_count"], 6)
        self.assertTrue(any(row["type_id"] == "commercial_invoice" for row in snap["types"]))

    def test_commercial_invoice_harness_detail(self) -> None:
        detail = registry_type_detail("commercial_invoice")
        self.assertIsNotNone(detail)
        assert detail is not None
        self.assertTrue(detail["harnesses"])
        harness = detail["harnesses"][0]
        self.assertEqual(harness["document_type_id"], "commercial_invoice")
        self.assertTrue(harness["fields"])


if __name__ == "__main__":
    unittest.main()

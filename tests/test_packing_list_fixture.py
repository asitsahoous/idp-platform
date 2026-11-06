from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.domains.registry import resolve_domain_binding
from idp_platform.providers.domain_harness import create_domain_harness


class PackingListFixtureTests(unittest.TestCase):
    def test_gross_weight_is_derived_from_data_rows(self) -> None:
        pack = Path(__file__).parents[1] / "src/idp_platform/domains/trade_finance/packing_list/v1"
        extracted = create_domain_harness(resolve_domain_binding("trade_finance", "packing_list", "v1")).extract(
            json.loads((pack / "fixture_parse_artifact.json").read_text())
        )
        self.assertEqual(extracted["gross_weight_kg"]["normalized_value"], "9903.00")
        self.assertTrue(all(item["row_type"] == "data" for item in extracted["gross_weight_kg"]["evidence"]))


if __name__ == "__main__":
    unittest.main()

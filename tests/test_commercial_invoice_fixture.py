"""Commercial Invoice v1 uses the shared pinned declarative harness."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.domains.registry import resolve_domain_binding, resolve_element_snapshot_refs
from idp_platform.providers.domain_harness import create_domain_harness


class CommercialInvoiceFixtureTests(unittest.TestCase):
    def test_registered_pack_resolves_text_skill_and_grounded_fixture_output(self) -> None:
        binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
        skills, cells = resolve_element_snapshot_refs(binding)
        self.assertEqual([item.element_kind for item in skills], ["Text"])
        self.assertEqual([item.element_kind for item in cells], ["Text"])
        pack = Path(__file__).parents[1] / "src/idp_platform/domains/trade_finance/commercial_invoice/v1"
        extracted = create_domain_harness(binding).extract(json.loads((pack / "fixture_parse_artifact.json").read_text()))
        self.assertEqual(extracted["beneficiary_name"]["normalized_value"], "MERIDIAN TEXTILE LTD")
        self.assertEqual(extracted["invoice_total"]["normalized_value"], "12500.00")
        self.assertEqual(extracted["port_of_loading"]["evidence"][0]["element_id"], "inv_e05")


if __name__ == "__main__":
    unittest.main()

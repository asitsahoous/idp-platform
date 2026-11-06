"""Insurance Document v1 uses the shared pinned declarative harness."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.domains.registry import resolve_domain_binding, resolve_element_snapshot_refs
from idp_platform.providers.domain_harness import create_domain_harness


class InsuranceDocumentFixtureTests(unittest.TestCase):
    def test_registered_pack_resolves_text_skill_and_grounded_fixture_output(self) -> None:
        binding = resolve_domain_binding("trade_finance", "insurance_document", "v1")
        skills, cells = resolve_element_snapshot_refs(binding)
        self.assertEqual([item.element_kind for item in skills], ["Text"])
        self.assertEqual([item.element_kind for item in cells], ["Text"])
        pack = Path(__file__).parents[1] / "src/idp_platform/domains/trade_finance/insurance_document/v1"
        extracted = create_domain_harness(binding).extract(json.loads((pack / "fixture_parse_artifact.json").read_text()))
        self.assertEqual(extracted["coverage_amount"]["normalized_value"], "13750.00")
        self.assertEqual(extracted["coverage_basis_percent"]["normalized_value"], "110.00")
        self.assertEqual(extracted["insured_name"]["evidence"][0]["element_id"], "ins_e03")


if __name__ == "__main__":
    unittest.main()

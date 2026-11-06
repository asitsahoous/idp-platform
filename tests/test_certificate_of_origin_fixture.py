"""Certificate of Origin v1 exercises shared Text, Checkbox, and Presence skills."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.domains.registry import resolve_domain_binding, resolve_element_snapshot_refs
from idp_platform.providers.domain_harness import create_domain_harness


class CertificateOfOriginFixtureTests(unittest.TestCase):
    def test_registered_pack_preserves_text_mark_and_stamp_evidence(self) -> None:
        binding = resolve_domain_binding("trade_finance", "certificate_of_origin", "v1")
        skills, cells = resolve_element_snapshot_refs(binding)
        self.assertEqual([item.element_kind for item in skills], ["Text", "CheckboxMarks", "Presence"])
        self.assertEqual([item.element_kind for item in cells], ["Text", "CheckboxMarks", "Presence"])
        pack = Path(__file__).parents[1] / "src/idp_platform/domains/trade_finance/certificate_of_origin/v1"
        extracted = create_domain_harness(binding).extract(json.loads((pack / "fixture_parse_artifact.json").read_text()))
        self.assertEqual(extracted["origin_criterion_mark"]["normalized_value"], "checked")
        self.assertTrue(extracted["chamber_stamp_present"]["normalized_value"])
        self.assertEqual(extracted["beneficiary_name"]["evidence"][0]["element_id"], "coa_e02")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest

from idp_platform.rules.engine import evaluate_rulebook_rules
from idp_platform.rules.registry import list_rule_catalogs, resolve_rule_catalog, validate_manifest_rules


def _field(value: object, element_id: str) -> dict:
    return {
        "normalized_value": value,
        "evidence": [{"element_id": element_id, "page": 1, "bbox": [1, 1, 2, 2], "quote": str(value)}],
    }


def _extractions() -> dict:
    return {
        "bill_of_lading": {
            "port_of_loading": _field("INMAA", "b1"),
            "port_of_discharge": _field("USLAX", "b2"),
            "gross_weight_kg": _field("9903.00", "b3"),
        },
        "commercial_invoice": {
            "port_of_loading": _field("INMAA", "i1"),
            "port_of_discharge": _field("USLAX", "i2"),
            "beneficiary_name": _field("MERIDIAN TEXTILE LTD", "i3"),
            "currency": _field("USD", "i4"),
            "invoice_total": _field("12500.00", "i5"),
        },
        "packing_list": {"gross_weight_kg": _field("9903.00", "p1")},
        "certificate_of_origin": {"beneficiary_name": _field("MERIDIAN TEXTILE LTD", "c1")},
        "insurance_document": {
            "currency": _field("USD", "n1"),
            "coverage_amount": _field("13750.00", "n2"),
            "coverage_basis_percent": _field("110.00", "n3"),
        },
    }


class RuleCatalogTests(unittest.TestCase):
    def test_catalog_lists_trade_finance_rulebook(self) -> None:
        books = list_rule_catalogs()
        ids = {entry["rulebook_id"] for entry in books}
        self.assertIn("ucp_isbp_lc_v1", ids)
        self.assertIn("claim_scrub_v1", ids)
        sectors = {entry["sector_id"] for entry in books}
        self.assertIn("healthcare", sectors)

    def test_engine_matches_lc_manifest_rules(self) -> None:
        catalog, digest = resolve_rule_catalog("trade_finance", "ucp_isbp_lc_v1", "1")
        self.assertTrue(digest)
        rule_ids = [
            "ports_match_credit",
            "gross_weight_consistent",
            "beneficiary_name_variance",
            "insurance_coverage_matches_cif",
        ]
        results = evaluate_rulebook_rules(catalog, rule_ids, _extractions())
        self.assertEqual([item["disposition"] for item in results], ["PASS"] * 4)
        self.assertEqual(results[-1]["required_coverage"], "13750.00")
        for item in results:
            self.assertIn("standard_refs", item)
            self.assertTrue(item["evidence"])

    def test_manifest_cannot_enable_deferred_rule(self) -> None:
        with self.assertRaises(ValueError):
            validate_manifest_rules(
                "trade_finance",
                "ucp_isbp_lc_v1",
                [{"rule_id": "latest_shipment_date_respected", "version": "1", "depends_on": ["bill_of_lading", "documentary_credit"]}],
            )


if __name__ == "__main__":
    unittest.main()

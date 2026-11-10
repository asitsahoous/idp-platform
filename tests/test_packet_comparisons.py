from __future__ import annotations

import unittest

from idp_platform.packets.comparisons import ComparisonInputError, evaluate_letter_of_credit_comparisons


def _field(value: object, element_id: str) -> dict:
    return {"normalized_value": value, "evidence": [{"element_id": element_id, "page": 1, "bbox": [1, 1, 2, 2], "quote": str(value)}]}


def _extractions() -> dict:
    return {
        "documentary_credit": {
            "beneficiary_name": _field("MERIDIAN TEXTILE LTD", "lc1"),
            "currency": _field("USD", "lc2"),
            "credit_amount": _field("13000.00", "lc3"),
            "amount_tolerance_percent": _field("5.00", "lc4"),
            "port_of_loading": _field("INMAA", "lc5"),
            "port_of_discharge": _field("USLAX", "lc6"),
        },
        "bill_of_lading": {"port_of_loading": _field("INMAA", "b1"), "port_of_discharge": _field("USLAX", "b2"), "gross_weight_kg": _field("9903.00", "b3")},
        "commercial_invoice": {"port_of_loading": _field("INMAA", "i1"), "port_of_discharge": _field("USLAX", "i2"), "beneficiary_name": _field("MERIDIAN TEXTILE LTD", "i3"), "currency": _field("USD", "i4"), "invoice_total": _field("12500.00", "i5")},
        "packing_list": {"gross_weight_kg": _field("9903.00", "p1")},
        "certificate_of_origin": {"beneficiary_name": _field("MERIDIAN TEXTILE LTD", "c1")},
        "insurance_document": {"currency": _field("USD", "n1"), "coverage_amount": _field("13750.00", "n2"), "coverage_basis_percent": _field("110.00", "n3")},
    }


class PacketComparisonTests(unittest.TestCase):
    def test_passing_comparisons_are_grounded(self) -> None:
        results = evaluate_letter_of_credit_comparisons(_extractions())
        self.assertEqual([item["disposition"] for item in results], ["PASS"] * 7)
        self.assertEqual(results[-1]["required_coverage"], "13750.00")
        self.assertTrue(all(item["evidence"] for item in results))

    def test_variances_are_review_candidates_not_decisions(self) -> None:
        values = _extractions()
        values["commercial_invoice"]["port_of_loading"] = _field("USNYC", "i1")
        values["packing_list"]["gross_weight_kg"] = _field("9999.00", "p1")
        values["certificate_of_origin"]["beneficiary_name"] = _field("MERIDIAN TEXTILES PRIVATE LIMITED", "c1")
        values["insurance_document"]["coverage_amount"] = _field("12000.00", "n2")
        results = evaluate_letter_of_credit_comparisons(values)
        failed = [item for item in results if item["disposition"] == "REVIEW_CANDIDATE"]
        self.assertGreaterEqual(len(failed), 3)
        codes = {item["reason_code"] for item in failed}
        self.assertTrue({"PORT_VARIANCE", "GROSS_WEIGHT_VARIANCE", "INSURANCE_COVERAGE_VARIANCE"} & codes)

    def test_missing_or_ungrounded_input_fails_closed(self) -> None:
        values = _extractions()
        values["packing_list"]["gross_weight_kg"] = {"normalized_value": "9903.00", "evidence": []}
        with self.assertRaisesRegex(ComparisonInputError, "Ungrounded"):
            evaluate_letter_of_credit_comparisons(values)


if __name__ == "__main__":
    unittest.main()

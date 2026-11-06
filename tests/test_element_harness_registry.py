"""Unit contracts for immutable platform element skills and type cells."""

from __future__ import annotations

import unittest

from idp_platform.domains.registry import (
    UnknownElementSnapshot,
    resolve_domain_binding,
    resolve_element_fields,
    resolve_element_skill_snapshot,
    resolve_element_snapshot_refs,
)


class ElementHarnessRegistryTests(unittest.TestCase):
    def test_bill_of_lading_resolves_all_three_layers_per_field(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        fields = resolve_element_fields(binding)

        self.assertEqual(len(fields), len(binding.element_contract["fields"]))
        self.assertEqual(
            {item.field["kind"] for item in fields},
            {"Text", "Table", "Derived", "Presence"},
        )
        for item in fields:
            self.assertEqual(item.field["kind"], item.platform_skill.element_kind)
            self.assertEqual(item.field["kind"], item.cell.element_kind)
            self.assertEqual(item.cell.version, "v1")
            self.assertEqual(len(item.platform_skill.digest), 64)
            self.assertEqual(len(item.cell.digest), 64)

    def test_certificate_of_insurance_shares_platform_skills_but_not_cells(self) -> None:
        bill = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        insurance = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        bill_skills, bill_cells = resolve_element_snapshot_refs(bill)
        insurance_skills, insurance_cells = resolve_element_snapshot_refs(insurance)

        self.assertEqual(
            {item.element_kind for item in bill_skills} & {item.element_kind for item in insurance_skills},
            {"Text", "Presence"},
        )
        self.assertNotEqual(
            {item.digest for item in bill_cells}, {item.digest for item in insurance_cells}
        )

    def test_every_supported_capability_has_a_versioned_platform_snapshot(self) -> None:
        kinds = (
            "Text", "Table", "KeyValue", "CheckboxMarks", "FreeText",
            "Presence", "Handwriting", "Derived",
        )
        snapshots = [resolve_element_skill_snapshot(kind) for kind in kinds]
        self.assertEqual({item.element_kind for item in snapshots}, set(kinds))
        self.assertTrue(all(item.version == "v1" and len(item.digest) == 64 for item in snapshots))

    def test_undeclared_element_kind_fails_closed(self) -> None:
        with self.assertRaisesRegex(UnknownElementSnapshot, "Unsupported element kind"):
            resolve_element_skill_snapshot("SignatureAuthenticity")


if __name__ == "__main__":
    unittest.main()

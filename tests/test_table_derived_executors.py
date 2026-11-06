"""Table and derived-value mechanics are reusable but type-configured."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.domains.registry import load_element_cell, resolve_domain_binding
from idp_platform.elements.executors import (
    ElementExecutionError,
    TableColumn,
    derive_decimal_sum,
    extract_table,
)
from idp_platform.providers.domain_harness import create_domain_harness


class TableDerivedExecutorTests(unittest.TestCase):
    @staticmethod
    def _bill_parse_artifact() -> dict:
        path = (
            Path(__file__).parents[1] / "src" / "idp_platform" / "domains" / "trade_finance"
            / "bill_of_lading" / "v1" / "fixture_parse_artifact.json"
        )
        return json.loads(path.read_text(encoding="utf-8"))

    def test_table_cell_configuration_handles_page_continuation_and_footer(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        config = load_element_cell(binding, "Table").executor_config
        columns = tuple(TableColumn(**column) for column in config["columns"])
        result = extract_table(
            self._bill_parse_artifact(), columns, total_labels=tuple(config["total_labels"])
        )

        self.assertEqual([row["line_id"] for row in result.rows], ["1", "2", "3"])
        self.assertEqual(result.rows[-1]["gross_weight_kg"], "1977.25")
        self.assertEqual(len(result.total_evidence_by_column["gross_weight_kg"]), 1)
        self.assertEqual(result.total_evidence_by_column["gross_weight_kg"][0]["quote"], "9,903.00")

    def test_derived_cell_uses_only_goods_weight_cell_evidence(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        table_config = load_element_cell(binding, "Table").executor_config
        derived_config = load_element_cell(binding, "Derived").executor_config
        table = extract_table(
            self._bill_parse_artifact(),
            tuple(TableColumn(**column) for column in table_config["columns"]),
            total_labels=tuple(table_config["total_labels"]),
        )
        derived = derive_decimal_sum(
            table.rows,
            derived_config["source_key"],
            table.evidence_by_column[derived_config["source_key"]],
            scale=derived_config["scale"],
        )

        self.assertEqual(derived.value, "9903.00")
        self.assertTrue(all(item["row_type"] == "data" for item in derived.evidence))
        self.assertTrue(all(item["cell_id"].endswith("c5") for item in derived.evidence))

    def test_invalid_table_shape_and_evidenceless_derivation_fail_closed(self) -> None:
        with self.assertRaisesRegex(ElementExecutionError, "fewer columns"):
            extract_table(
                {"elements": [{"element_id": "short", "page": 1, "kind": "table", "rows": [
                    {"cells": [{"cell_id": "one", "text": "1"}]}
                ]}]},
                (TableColumn("first", 0, "text"), TableColumn("second", 1, "text")),
            )
        with self.assertRaisesRegex(ElementExecutionError, "source evidence"):
            derive_decimal_sum([{"amount": "1.00"}], "amount", [])

    def test_bill_of_lading_harness_reads_its_cell_config(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        harness = create_domain_harness(binding)
        initial = harness.extract(self._bill_parse_artifact())
        verification = harness.verify(self._bill_parse_artifact(), initial)
        self.assertEqual(verification["retry_fields"], ["gross_weight_kg"])
        repaired = harness.retry(self._bill_parse_artifact(), initial, "gross_weight_kg")
        self.assertEqual(repaired["gross_weight_kg"]["normalized_value"], "9903.00")
        self.assertEqual(harness.verify(self._bill_parse_artifact(), repaired), {"errors": [], "retry_fields": []})


if __name__ == "__main__":
    unittest.main()

"""Deterministic Packing List fixture harness using shared table mechanics."""
from __future__ import annotations

import re
from typing import Any

from idp_platform.elements.executors import ElementExecutionError, TableColumn, derive_decimal_sum, extract_table


class PackingListFixtureHarness:
    def __init__(self, table_config: dict[str, Any], derived_config: dict[str, Any]) -> None:
        self.columns = tuple(TableColumn(**item) for item in table_config["columns"])
        self.labels = tuple(table_config["total_labels"])
        self.source_key = derived_config["source_key"]
        self.scale = derived_config["scale"]

    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]: return []

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        elements = {item["element_id"]: item for item in parse_artifact.get("elements", [])}
        try:
            table = extract_table(parse_artifact, self.columns, total_labels=self.labels)
            rows = list(table.rows)
            data_evidence = list(table.data_evidence)
            weight = derive_decimal_sum(table.rows, self.source_key, table.evidence_by_column[self.source_key], scale=self.scale)
            weight_val = weight.value
            weight_ev = list(weight.evidence)
        except ElementExecutionError:
            rows = []
            data_evidence = []
            weight_val = None
            weight_ev = []

        def text(key: str, pattern: str) -> dict[str, Any]:
            e = elements.get(key)
            if e is None:
                return {"normalized_value": None, "null_reason": "missing_source_element", "evidence": []}
            m = re.search(pattern, e.get("text", ""))
            val = m.group(1).strip() if m and m.group(1) is not None else None
            return {
                "normalized_value": val,
                "null_reason": None if val is not None else "pattern_not_matched",
                "evidence": [{"element_id": key, "page": e["page"], "bbox": e["bbox"], "quote": e.get("text", "")}],
            }

        return {
            "packing_list_number": text("pl_e01", r"Packing List No:\s*(.+)$"),
            "beneficiary_name": text("pl_e02", r"Beneficiary:\s*(.+)$"),
            "goods_lines": {
                "normalized_value": rows or None,
                "null_reason": None if rows else "missing_source_element",
                "evidence": data_evidence,
            },
            "gross_weight_kg": {
                "normalized_value": weight_val,
                "null_reason": None if weight_val is not None else "missing_source_element",
                "evidence": weight_ev,
            },
        }

    def verify(self, parse_artifact, extraction): return {"errors": [], "retry_fields": []}
    def retry(self, parse_artifact, extraction, field_id): return extraction
    def retry_attempt(self, extraction, field_id): raise ValueError("Packing List has no retryable field")

    def apply_rules(self, extraction, attempts):
        rules = []
        for field_id, field_data in sorted(extraction.items()):
            if field_data.get("normalized_value") is None and field_data.get("null_reason") == "missing_source_element":
                rules.append({
                    "rule_id": f"missing_source_element:{field_id}",
                    "field_id": field_id,
                    "result": "exception",
                    "reason": "missing_source_element",
                    "evidence": field_data.get("evidence", []),
                })
        return rules

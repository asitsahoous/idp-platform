"""Deterministic Packing List fixture harness using shared table mechanics."""
from __future__ import annotations

import re
from typing import Any

from idp_platform.elements.executors import TableColumn, derive_decimal_sum, extract_table


class PackingListFixtureHarness:
    def __init__(self, table_config: dict[str, Any], derived_config: dict[str, Any]) -> None:
        self.columns = tuple(TableColumn(**item) for item in table_config["columns"])
        self.labels = tuple(table_config["total_labels"])
        self.source_key = derived_config["source_key"]
        self.scale = derived_config["scale"]

    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]: return []
    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        elements = {item["element_id"]: item for item in parse_artifact["elements"]}
        table = extract_table(parse_artifact, self.columns, total_labels=self.labels)
        weight = derive_decimal_sum(table.rows, self.source_key, table.evidence_by_column[self.source_key], scale=self.scale)
        def text(key: str, value: str) -> dict[str, Any]:
            e = elements[key]; return {"normalized_value": value, "null_reason": None, "evidence": [{"element_id": key, "page": e["page"], "bbox": e["bbox"], "quote": e["text"]}]}
        return {"packing_list_number": text("pl_e01", re.search(r"Packing List No:\s*(.+)$", elements["pl_e01"]["text"]).group(1)),
                "beneficiary_name": text("pl_e02", re.search(r"Beneficiary:\s*(.+)$", elements["pl_e02"]["text"]).group(1)),
                "goods_lines": {"normalized_value": list(table.rows), "null_reason": None, "evidence": list(table.data_evidence)},
                "gross_weight_kg": {"normalized_value": weight.value, "null_reason": None, "evidence": list(weight.evidence)}}
    def verify(self, parse_artifact, extraction): return {"errors": [], "retry_fields": []}
    def retry(self, parse_artifact, extraction, field_id): return extraction
    def retry_attempt(self, extraction, field_id): raise ValueError("Packing List has no retryable field")
    def apply_rules(self, extraction, attempts): return []

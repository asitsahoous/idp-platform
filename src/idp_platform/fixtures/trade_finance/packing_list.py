"""Deterministic Packing List fixture harness using shared table mechanics."""
from __future__ import annotations

import re
from decimal import Decimal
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

        text_blocks = [
            el
            for el in parse_artifact.get("elements", [])
            if isinstance(el, dict)
            and el.get("kind") == "text_block"
            and isinstance(el.get("text"), str)
        ]
        non_summary = [
            el
            for el in text_blocks
            if not str(el.get("element_id", "")).endswith("-summary")
            and el.get("element_id") != "docling-text-1"
        ]
        ordered = non_summary + [el for el in text_blocks if el not in non_summary]

        def text(key: str, field_id: str, patterns: tuple[str, ...]) -> dict[str, Any]:
            e = elements.get(key)
            if e is not None:
                m = re.search(patterns[0], e.get("text", ""))
                val = m.group(1).strip() if m and m.group(1) is not None else None
                return {
                    "normalized_value": val,
                    "null_reason": None if val is not None else "pattern_not_matched",
                    "evidence": [{"element_id": key, "page": e["page"], "bbox": e["bbox"], "quote": e.get("text", "")}],
                }
            for pat in patterns:
                for cand in ordered:
                    for line in cand.get("text", "").splitlines() or [cand.get("text", "")]:
                        line_s = line.strip()
                        m = re.search(pat, line_s, flags=re.IGNORECASE)
                        if m and m.lastindex and m.group(1) is not None and m.group(1).strip():
                            return {
                                "normalized_value": m.group(1).strip(),
                                "null_reason": None,
                                "evidence": [{
                                    "element_id": cand["element_id"],
                                    "page": cand["page"],
                                    "bbox": cand["bbox"],
                                    "quote": line_s,
                                }],
                            }
            from idp_platform.fixtures.declarative import search_text_field

            ov_val, ov_ev, ov_null = search_text_field(
                parse_artifact, {"field_id": field_id, "document_type_id": "packing_list"}
            )
            if ov_val is not None and ov_ev:
                return {"normalized_value": ov_val, "null_reason": None, "evidence": ov_ev}
            return {"normalized_value": None, "null_reason": ov_null or "missing_source_element", "evidence": []}

        if weight_val is None:
            for cand in ordered:
                for line in cand.get("text", "").splitlines() or [cand.get("text", "")]:
                    line_s = line.strip()
                    m = re.search(r"Gross\s+weight:\s*([0-9][0-9,]*(?:\.\d+)?)", line_s, flags=re.IGNORECASE)
                    if m:
                        weight_val = format(Decimal(m.group(1).replace(",", "")), f".{self.scale}f")
                        weight_ev = [{
                            "element_id": cand["element_id"],
                            "page": cand["page"],
                            "bbox": cand["bbox"],
                            "quote": line_s,
                        }]
                        break
                if weight_val is not None:
                    break
            if weight_val is None:
                from idp_platform.fixtures.declarative import search_text_field

                ov_w, ov_w_ev, _ = search_text_field(
                    parse_artifact, {"field_id": "gross_weight_kg", "document_type_id": "packing_list"}
                )
                if ov_w is not None and ov_w_ev:
                    weight_val = format(Decimal(ov_w.replace(",", "")), f".{self.scale}f")
                    weight_ev = ov_w_ev

        return {
            "packing_list_number": text("pl_e01", "packing_list_number", (r"Packing List No:\s*(.+)$", r"Shipment\s+ref:\s*([^\n\r]+)")),
            "beneficiary_name": text("pl_e02", "beneficiary_name", (r"Beneficiary:\s*(.+)$", r"Seller:\s*([^\n\r]+)")),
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

"""Deterministic M1 Bill of Lading harness over the supplied parse fixture."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from idp_platform.elements.executors import (
    ElementExecutionError,
    TableColumn,
    TableExecution,
    detect_presence,
    derive_decimal_sum,
    extract_table,
)


def _by_id(parse_artifact: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {element["element_id"]: element for element in parse_artifact["elements"]}


def _region(element: dict[str, Any], quote: str | None = None, **extra: Any) -> dict[str, Any]:
    region = {
        "element_id": element["element_id"],
        "page": element["page"],
        "bbox": element.get("bbox"),
    }
    if quote is not None:
        region["quote"] = quote
    region.update(extra)
    return region


def _text_field(element: dict[str, Any], value: Any, quote: str | None = None, null_reason: str | None = None) -> dict[str, Any]:
    return {
        "normalized_value": value,
        "null_reason": null_reason or ("not_present" if value is None else None),
        "evidence": [_region(element, quote or element.get("text", ""))],
    }


class BillOfLadingFixtureHarness:
    def __init__(
        self, table_config: dict[str, Any], derived_config: dict[str, Any], presence_config: dict[str, Any],
    ) -> None:
        if set(table_config) != {"columns", "total_labels"}:
            raise ValueError("Bill of Lading table cell has an unsupported executor config")
        columns = table_config["columns"]
        labels = table_config["total_labels"]
        if not isinstance(columns, list) or not isinstance(labels, list):
            raise ValueError("Bill of Lading table cell config must contain lists")
        try:
            self._columns = tuple(TableColumn(**column) for column in columns)
        except (TypeError, ValueError) as exc:
            raise ValueError("Bill of Lading table cell has invalid columns") from exc
        if not labels or any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError("Bill of Lading table cell has invalid total labels")
        self._total_labels = tuple(labels)
        if set(derived_config) != {"operation", "source_field", "source_key", "scale"}:
            raise ValueError("Bill of Lading derived cell has an unsupported executor config")
        if derived_config["operation"] != "decimal_sum" or derived_config["source_field"] != "goods_lines":
            raise ValueError("Bill of Lading derived cell must declare goods-line decimal summation")
        if not isinstance(derived_config["source_key"], str) or type(derived_config["scale"]) is not int:
            raise ValueError("Bill of Lading derived cell has invalid source configuration")
        self._derived_source_key = derived_config["source_key"]
        self._derived_scale = derived_config["scale"]
        if set(presence_config) != {"element_ids", "allowed_kinds", "illegible_token"}:
            raise ValueError("Bill of Lading presence cell has an unsupported executor config")
        element_ids = presence_config["element_ids"]
        allowed_kinds = presence_config["allowed_kinds"]
        if (
            not isinstance(element_ids, list) or not element_ids
            or any(not isinstance(item, str) or not item for item in element_ids)
            or not isinstance(allowed_kinds, list) or not allowed_kinds
            or any(not isinstance(item, str) or not item for item in allowed_kinds)
            or not isinstance(presence_config["illegible_token"], str)
            or not presence_config["illegible_token"].strip()
        ):
            raise ValueError("Bill of Lading presence cell has invalid configuration")
        self._presence_element_ids = tuple(element_ids)
        self._presence_kinds = tuple(allowed_kinds)
        self._illegible_token = presence_config["illegible_token"].upper()

    def _table(self, parse_artifact: dict[str, Any]) -> TableExecution:
        return extract_table(parse_artifact, self._columns, total_labels=self._total_labels)

    def _footer_weight(self, table: TableExecution) -> dict[str, Any] | None:
        values = table.total_evidence_by_column.get(self._derived_source_key, ())
        return values[-1] if values else None

    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]:
        footer = self._footer_weight(self._table(parse_artifact))
        if footer is None:
            return []
        return [{
            "field_id": "gross_weight_kg",
            "attempt": 1,
            "source": "fixture_table_read",
            "value": format(Decimal(footer["quote"].replace(",", "")), ".2f"),
            "evidence": [footer],
            "outcome": "rejected",
            "reason": "Footer total is a cross-check, not the source for the derived field.",
        }]

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        elements = _by_id(parse_artifact)
        e03, e04, e05, e06, e07 = (elements[key] for key in ("doc_e03", "doc_e04", "doc_e05", "doc_e06", "doc_e07"))
        e08, e09, e02, e12 = (elements[key] for key in ("doc_e08", "doc_e09", "doc_e02", "doc_e12"))
        bl_number = re.search(r"B/L No:\s*(.+)$", e03["text"]).group(1).strip()
        booking = re.search(r"Booking No:\s*(.+)$", e04["text"]).group(1).strip()
        shipper = re.search(r"Shipper:\s*([^,]+)", e05["text"]).group(1).strip()
        consignee_text = e06["text"].split(":", 1)[1].strip()
        notify = re.search(r"Notify Party:\s*([^,]+)", e07["text"]).group(1).strip()
        vessel = re.search(r"Vessel:\s*(.*?)\s+Voyage:", e08["text"]).group(1).strip()
        voyage = re.search(r"Voyage:\s*(.+)$", e08["text"]).group(1).strip()
        ports = re.findall(r"\(([A-Z]{5})\)", e09["text"])
        title = elements["doc_e02"]["text"].upper()
        original_or_copy = "draft" if "DRAFT" in title else "copy" if "COPY" in title else "original"
        table = self._table(parse_artifact)
        goods_lines = list(table.rows)
        row_evidence = [*table.data_evidence, *table.total_evidence]
        footer_weight = self._footer_weight(table)
        if footer_weight is None:
            gross_weight = None
            weight_evidence = []
            null_reason = "not_present"
        else:
            gross_weight = format(Decimal(footer_weight["quote"].replace(",", "")), ".2f")
            weight_evidence = [footer_weight]
            null_reason = None
        issued_to_order = bool(re.search(r"\bto the order of\b", consignee_text, re.I))
        presence = detect_presence(
            parse_artifact, self._presence_element_ids, allowed_kinds=self._presence_kinds,
        )
        legibility = "low" if self._illegible_token in e12["text"].upper() else "legible"
        return {
            "bl_number": _text_field(e03, bl_number),
            "booking_number": _text_field(e04, booking),
            "shipper_name": _text_field(e05, shipper),
            "consignee_name": _text_field(e06, None, consignee_text, "not_present"),
            "notify_party": _text_field(e07, notify),
            "issued_to_order": _text_field(e06, issued_to_order, consignee_text),
            "vessel_name": _text_field(e08, vessel, f"Vessel: {vessel}"),
            "voyage_number": _text_field(e08, voyage, f"Voyage: {voyage}"),
            "port_of_loading": _text_field(e09, ports[0] if len(ports) > 0 else None, e09["text"]),
            "port_of_discharge": _text_field(e09, ports[1] if len(ports) > 1 else None, e09["text"]),
            "original_or_copy": _text_field(e02, original_or_copy, e02["text"]),
            "goods_lines": {"normalized_value": goods_lines or None, "null_reason": None if goods_lines else "not_present", "evidence": row_evidence},
            "gross_weight_kg": {"normalized_value": gross_weight, "null_reason": null_reason, "evidence": weight_evidence},
            "endorsement_present": {
                "normalized_value": presence.state == "present", "null_reason": None,
                "evidence": list(presence.evidence),
            },
            "endorsement_legibility": {
                "normalized_value": legibility if presence.state == "present" else None,
                "null_reason": None if presence.state == "present" else "not_applicable",
                "evidence": list(presence.evidence),
            },
        }

    def verify(self, parse_artifact: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]:
        field = extraction["gross_weight_kg"]
        if any(item.get("row_type") == "total" for item in field.get("evidence", [])):
            return {
                "errors": ["gross_weight_kg: evidence points at the footer total; derive from goods lines"],
                "retry_fields": ["gross_weight_kg"],
            }
        lines = extraction.get("goods_lines", {}).get("normalized_value") or []
        table = self._table(parse_artifact)
        try:
            expected = derive_decimal_sum(
                lines, self._derived_source_key, table.evidence_by_column[self._derived_source_key],
                scale=self._derived_scale,
            )
        except ElementExecutionError as exc:
            return {"errors": [f"gross_weight_kg: {exc}"], "retry_fields": []}
        if field.get("normalized_value") != expected.value:
            return {
                "errors": ["gross_weight_kg: derived value does not equal the goods-line sum"],
                "retry_fields": ["gross_weight_kg"],
            }
        footer = self._footer_weight(table)
        if footer is None:
            return {
                "errors": ["gross_weight_kg: footer total is absent for the required cross-check"],
                "retry_fields": [],
            }
        footer_value = format(Decimal(footer["quote"].replace(",", "")), ".2f")
        if field.get("normalized_value") != footer_value:
            return {
                "errors": ["gross_weight_kg: derived value does not equal the footer total"],
                "retry_fields": [],
            }
        return {"errors": [], "retry_fields": []}

    def retry(self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        if field_id != "gross_weight_kg":
            return extraction
        lines = extraction.get("goods_lines", {}).get("normalized_value") or []
        table = self._table(parse_artifact)
        value = derive_decimal_sum(
            lines, self._derived_source_key, table.evidence_by_column[self._derived_source_key],
            scale=self._derived_scale,
        )
        updated = {**extraction}
        updated["gross_weight_kg"] = {
            "normalized_value": value.value, "null_reason": None, "evidence": list(value.evidence),
        }
        return updated

    def retry_attempt(self, extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        field = extraction[field_id]
        return {
            "field_id": field_id,
            "attempt": 2,
            "source": "goods_line_derivation",
            "value": field["normalized_value"],
            "evidence": field["evidence"],
            "outcome": "accepted",
            "reason": "Derived from goods-line rows; the footer remains a cross-check only.",
        }

    def apply_rules(self, extraction: dict[str, Any], attempts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rules: list[dict[str, Any]] = []
        if extraction["issued_to_order"]["normalized_value"]:
            legibility = extraction["endorsement_legibility"]["normalized_value"]
            if not extraction["endorsement_present"]["normalized_value"] or legibility in {"low", "illegible"}:
                rules.append({
                    "rule_id": "endorsement_presence",
                    "field_id": "endorsement_legibility",
                    "result": "exception",
                    "evidence": extraction["endorsement_legibility"]["evidence"],
                })
        weight_attempts = [item for item in attempts if item.get("field_id") == "gross_weight_kg"]
        rules.append({
            "rule_id": "goods_table_cross_check",
            "field_id": "gross_weight_kg",
            "result": "pass_after_retry" if len(weight_attempts) > 1 else "pass",
            "derived_value": extraction["gross_weight_kg"]["normalized_value"],
            "evidence": extraction["gross_weight_kg"]["evidence"],
        })
        return rules

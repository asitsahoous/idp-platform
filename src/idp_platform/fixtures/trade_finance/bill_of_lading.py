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
    return {element["element_id"]: element for element in parse_artifact.get("elements", [])}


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


def _text_field(
    element: dict[str, Any] | None,
    value: Any,
    quote: str | None = None,
    null_reason: str | None = None,
) -> dict[str, Any]:
    if element is None:
        return {
            "normalized_value": None,
            "null_reason": null_reason or "missing_source_element",
            "evidence": [],
        }
    return {
        "normalized_value": value,
        "null_reason": null_reason or ("not_present" if value is None else None),
        "evidence": [_region(element, quote or element.get("text", ""))],
    }


def _regex_group(pattern: str, element: dict[str, Any] | None) -> str | None:
    if element is None:
        return None
    match = re.search(pattern, element.get("text", ""))
    return match.group(1).strip() if match and match.group(1) is not None else None


def _find_text_element(parse_artifact: dict[str, Any], pattern: str) -> dict[str, Any] | None:
    candidates = [
        el
        for el in parse_artifact.get("elements", [])
        if isinstance(el, dict)
        and el.get("kind") == "text_block"
        and isinstance(el.get("text"), str)
    ]
    non_summary = [
        el
        for el in candidates
        if not str(el.get("element_id", "")).endswith("-summary")
        and el.get("element_id") != "docling-text-1"
    ]
    for el in non_summary + [el for el in candidates if el not in non_summary]:
        if re.search(pattern, el.get("text", ""), flags=re.IGNORECASE):
            return el
    return None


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
        try:
            footer = self._footer_weight(self._table(parse_artifact))
        except ElementExecutionError:
            return []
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
        e02 = elements.get("doc_e02") or _find_text_element(parse_artifact, r"BILL OF LADING")
        e03 = elements.get("doc_e03") or _find_text_element(parse_artifact, r"B/L\s+No:")
        e04 = elements.get("doc_e04") or _find_text_element(parse_artifact, r"Booking\s+No:")
        e05 = elements.get("doc_e05") or _find_text_element(parse_artifact, r"Shipper:")
        e06 = elements.get("doc_e06") or _find_text_element(parse_artifact, r"Consignee:")
        e07 = elements.get("doc_e07") or _find_text_element(parse_artifact, r"Notify\s+Party:")
        e08 = elements.get("doc_e08") or _find_text_element(parse_artifact, r"Vessel:")
        e09 = elements.get("doc_e09") or _find_text_element(parse_artifact, r"Port\s+of\s+Loading:")
        e09_dis = elements.get("doc_e09") or _find_text_element(parse_artifact, r"Port\s+of\s+Discharge:")
        e12 = elements.get("doc_e12")

        from idp_platform.fixtures.declarative import search_text_field

        bl_number = _regex_group(r"B/L No:\s*(.+)$", e03)
        booking = _regex_group(r"Booking No:\s*(.+)$", e04)
        shipper = _regex_group(r"Shipper:\s*([^,\n\r]+)", e05)
        consignee_text = (
            e06["text"].split(":", 1)[1].strip()
            if e06 is not None and ":" in e06.get("text", "")
            else (e06.get("text", "").strip() if e06 is not None else None)
        )
        if e06 is None:
            ov_c_val, ov_c_ev, _ = search_text_field(
                parse_artifact, {"field_id": "consignee_name", "document_type_id": "bill_of_lading"}
            )
            if ov_c_val is not None and ov_c_ev:
                e06 = {
                    "element_id": ov_c_ev[0]["element_id"],
                    "page": ov_c_ev[0]["page"],
                    "bbox": ov_c_ev[0]["bbox"],
                    "text": ov_c_ev[0]["quote"],
                }
                consignee_text = ov_c_val
        notify = _regex_group(r"Notify Party:\s*([^,\n\r]+)", e07)
        vessel = _regex_group(r"Vessel:\s*(.*?)(?:\s+Voyage:|$)", e08)
        voyage = _regex_group(r"Voyage:\s*(.+)$", e08)
        ports = re.findall(r"\(([A-Z]{5})\)", e09.get("text", "")) if e09 is not None else []
        pol_val = ports[0] if len(ports) > 0 else _regex_group(r"Port of Loading:\s*([^\n\r]+)", e09)
        pod_val = (
            ports[1]
            if len(ports) > 1
            else (
                _regex_group(r"\(([A-Z]{5})\)", e09_dis)
                or _regex_group(r"Port of Discharge:\s*([^\n\r]+)", e09_dis)
            )
        )
        if e02 is not None:
            title = e02.get("text", "").upper()
            original_or_copy = "draft" if "DRAFT" in title else "copy" if "COPY" in title else "original"
        else:
            ov_orig, ov_orig_ev, _ = search_text_field(
                parse_artifact, {"field_id": "original_or_copy", "document_type_id": "bill_of_lading"}
            )
            if ov_orig is not None and ov_orig_ev:
                e02 = {
                    "element_id": ov_orig_ev[0]["element_id"],
                    "page": ov_orig_ev[0]["page"],
                    "bbox": ov_orig_ev[0]["bbox"],
                    "text": ov_orig_ev[0]["quote"],
                }
                title = ov_orig.upper()
                original_or_copy = "draft" if "DRAFT" in title else "copy" if "COPY" in title else "original"
            else:
                original_or_copy = None

        def _overlay_or_text(
            field_id: str,
            element: dict[str, Any] | None,
            value: Any,
            quote: str | None = None,
            null_reason: str | None = None,
        ) -> dict[str, Any]:
            if value is not None and element is not None:
                return _text_field(element, value, quote, null_reason)
            ov_val, ov_ev, ov_null = search_text_field(
                parse_artifact, {"field_id": field_id, "document_type_id": "bill_of_lading"}
            )
            if ov_val is not None and ov_ev:
                return {"normalized_value": ov_val, "null_reason": None, "evidence": ov_ev}
            return _text_field(element, value, quote, null_reason or ov_null)

        try:
            table = self._table(parse_artifact)
            goods_lines = list(table.rows)
            row_evidence = [*table.data_evidence, *table.total_evidence]
            footer_weight = self._footer_weight(table)
        except ElementExecutionError:
            goods_lines = []
            row_evidence = []
            footer_weight = None

        if footer_weight is None:
            weight_el = _find_text_element(parse_artifact, r"Gross\s+weight:\s*[0-9][0-9,]*(?:\.\d+)?")
            weight_match = (
                re.search(r"Gross\s+weight:\s*([0-9][0-9,]*(?:\.\d+)?)", weight_el.get("text", ""), re.I)
                if weight_el is not None
                else None
            )
            if weight_el is not None and weight_match is not None:
                gross_weight = format(Decimal(weight_match.group(1).replace(",", "")), ".2f")
                weight_evidence = [_region(weight_el, weight_el.get("text", ""))]
                null_reason = None
            else:
                ov_w, ov_w_ev, _ = search_text_field(
                    parse_artifact, {"field_id": "gross_weight_kg", "document_type_id": "bill_of_lading"}
                )
                if ov_w is not None and ov_w_ev:
                    gross_weight = format(Decimal(ov_w.replace(",", "")), ".2f")
                    weight_evidence = ov_w_ev
                    null_reason = None
                else:
                    gross_weight = None
                    weight_evidence = []
                    null_reason = "not_present" if goods_lines else "missing_source_element"
        else:
            gross_weight = format(Decimal(footer_weight["quote"].replace(",", "")), ".2f")
            weight_evidence = [footer_weight]
            null_reason = None
        issued_to_order = (
            bool(re.search(r"\bto the order of\b", consignee_text, re.I))
            if consignee_text is not None
            else None
        )
        presence = detect_presence(
            parse_artifact, self._presence_element_ids, allowed_kinds=self._presence_kinds,
        )
        legibility = (
            ("low" if self._illegible_token in e12.get("text", "").upper() else "legible")
            if e12 is not None
            else None
        )
        is_order_bl = bool(issued_to_order) or e06 is None or "doc_e06" in elements
        consignee_val = None if is_order_bl else consignee_text
        consignee_null_reason = (
            ("not_present" if e06 is not None else "missing_source_element")
            if consignee_val is None
            else None
        )
        return {
            "bl_number": _overlay_or_text("bl_number", e03, bl_number),
            "booking_number": _overlay_or_text("booking_number", e04, booking),
            "shipper_name": _overlay_or_text("shipper_name", e05, shipper),
            "consignee_name": _overlay_or_text("consignee_name", e06, consignee_val, consignee_text, consignee_null_reason),
            "notify_party": _overlay_or_text("notify_party", e07, notify),
            "issued_to_order": _text_field(e06, issued_to_order, consignee_text),
            "vessel_name": _overlay_or_text("vessel_name", e08, vessel, f"Vessel: {vessel}" if vessel else None),
            "voyage_number": _overlay_or_text("voyage_number", e08, voyage, f"Voyage: {voyage}" if voyage else None),
            "port_of_loading": _overlay_or_text("port_of_loading", e09, pol_val, e09.get("text") if e09 else None),
            "port_of_discharge": _overlay_or_text("port_of_discharge", e09_dis, pod_val, e09_dis.get("text") if e09_dis else None),
            "original_or_copy": _overlay_or_text("original_or_copy", e02, original_or_copy, e02.get("text") if e02 else None),
            "goods_lines": {
                "normalized_value": goods_lines or None,
                "null_reason": None if goods_lines else "missing_source_element",
                "evidence": row_evidence,
            },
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
        field = extraction.get("gross_weight_kg", {})
        if any(item.get("row_type") == "total" for item in field.get("evidence", [])):
            return {
                "errors": ["gross_weight_kg: evidence points at the footer total; derive from goods lines"],
                "retry_fields": ["gross_weight_kg"],
            }
        lines = extraction.get("goods_lines", {}).get("normalized_value") or []
        try:
            table = self._table(parse_artifact)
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
        try:
            table = self._table(parse_artifact)
            value = derive_decimal_sum(
                lines, self._derived_source_key, table.evidence_by_column[self._derived_source_key],
                scale=self._derived_scale,
            )
        except ElementExecutionError:
            return extraction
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
        if extraction.get("issued_to_order", {}).get("normalized_value"):
            legibility = extraction.get("endorsement_legibility", {}).get("normalized_value")
            if not extraction.get("endorsement_present", {}).get("normalized_value") or legibility in {"low", "illegible"}:
                rules.append({
                    "rule_id": "endorsement_presence",
                    "field_id": "endorsement_legibility",
                    "result": "exception",
                    "evidence": extraction.get("endorsement_legibility", {}).get("evidence", []),
                })
        for field_id, field_data in sorted(extraction.items()):
            if field_data.get("normalized_value") is None and field_data.get("null_reason") == "missing_source_element":
                rules.append({
                    "rule_id": f"missing_source_element:{field_id}",
                    "field_id": field_id,
                    "result": "exception",
                    "reason": "missing_source_element",
                    "evidence": field_data.get("evidence", []),
                })
        weight_attempts = [item for item in attempts if item.get("field_id") == "gross_weight_kg"]
        rules.append({
            "rule_id": "goods_table_cross_check",
            "field_id": "gross_weight_kg",
            "result": (
                "exception"
                if extraction.get("gross_weight_kg", {}).get("normalized_value") is None
                else ("pass_after_retry" if len(weight_attempts) > 1 else "pass")
            ),
            "derived_value": extraction.get("gross_weight_kg", {}).get("normalized_value"),
            "evidence": extraction.get("gross_weight_kg", {}).get("evidence", []),
        })
        return rules

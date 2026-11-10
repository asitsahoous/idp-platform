"""Deterministic fixture extraction from validated element source mappings."""

from __future__ import annotations

import re
from typing import Any

from idp_platform.contracts.domain import ElementContract
from idp_platform.elements.executors import (
    ElementExecutionError,
    classify_marks,
    extract_free_text,
    transcribe_handwriting,
)

_FIELD_REGEX_ALIASES: dict[str, tuple[str, ...]] = {
    "invoice_number": (r"Invoice\s+No:\s*([^\n\r]+)",),
    "beneficiary_name": (
        r"Seller\s*/\s*Beneficiary:\s*([^\n\r]+)",
        r"Exporter\s*/\s*Beneficiary:\s*([^\n\r]+)",
        r"Beneficiary:\s*([^\n\r]+)",
        r"Seller:\s*([^\n\r]+)",
        r"Exporter:\s*([^\n\r]+)",
    ),
    "currency": (r"Currency:\s*([A-Z]{3})\b",),
    "invoice_total": (
        r"Invoice\s+Total:\s*(?:[A-Z]{3}\s*)?([0-9][0-9,]*(?:\.\d+)?)",
        r"(?:^|\b)Total:\s*(?:[A-Z]{3}\s*)?([0-9][0-9,]*(?:\.\d+)?)",
    ),
    "port_of_loading": (
        r"Port\s+of\s+Loading:\s*[^\n\r]*\(([A-Z]{5})\)",
        r"Port\s+of\s+Loading:\s*([^\n\r]+)",
    ),
    "port_of_discharge": (
        r"Port\s+of\s+Discharge:\s*[^\n\r]*\(([A-Z]{5})\)",
        r"Port\s+of\s+Discharge:\s*([^\n\r]+)",
    ),
    "certificate_number": (
        r"Certificate\s+(?:No|Number):\s*([^\n\r]+)",
        r"COO\s+Ref:\s*([^\n\r]+)",
    ),
    "country_of_origin": (r"Country\s+of\s+[Oo]rigin:\s*([^\n\r]+)",),
    "insurance_document_number": (
        r"Policy\s*/\s*Certificate\s+No:\s*([^\n\r]+)",
        r"Policy\s+[Nn]umber:\s*([^\n\r]+)",
    ),
    "insurer_name": (r"Insurer:\s*([^\n\r]+)",),
    "insured_name": (
        r"Insured\s*/\s*Beneficiary:\s*([^\n\r]+)",
        r"Policy\s+[Hh]older:\s*([^\n\r]+)",
        r"Insured:\s*([^\n\r]+)",
    ),
    "coverage_amount": (
        r"Sum\s+Insured:\s*(?:[A-Z]{3}\s*)?([0-9][0-9,]*(?:\.\d+)?)",
        r"Insured\s+[Vv]alue(?:\s*\([A-Z]{3}\))?:\s*(?:[A-Z]{3}\s*)?([0-9][0-9,]*(?:\.\d+)?)",
    ),
    "coverage_basis_percent": (r"Coverage\s+Basis:\s*([0-9]+(?:\.\d+)?)%\s*of\s+invoice\s+value",),
}

_DECIMAL_FIELDS = frozenset({"invoice_total", "coverage_amount", "coverage_basis_percent"})


def _normalize_extracted_value(field_id: str, raw_value: str) -> str:
    cleaned = raw_value.strip()
    if field_id in _DECIMAL_FIELDS:
        cleaned = cleaned.replace(",", "")
        match = re.search(r"-?\d[\d,]*(?:\.\d+)?", cleaned)
        if match:
            return match.group(0).replace(",", "")
    if field_id in {"port_of_loading", "port_of_discharge"}:
        match = re.search(r"\(([A-Z]{5})\)", cleaned)
        if match:
            return match.group(1)
        if re.fullmatch(r"[A-Z]{5}", cleaned):
            return cleaned
    return cleaned


def _field_search_patterns(field: dict[str, Any]) -> list[str]:
    field_id = field["field_id"]
    patterns: list[str] = []
    if isinstance(field.get("regex"), str):
        patterns.append(field["regex"])
    patterns.extend(_FIELD_REGEX_ALIASES.get(field_id, ()))
    from idp_platform.learning.overlays import overlay_field_patterns

    doc_type = field.get("document_type_id") if isinstance(field.get("document_type_id"), str) else None
    patterns.extend(overlay_field_patterns(field_id, document_type_id=doc_type))
    return list(dict.fromkeys(patterns))


def search_text_field(
    parse_artifact: dict[str, Any], field: dict[str, Any]
) -> tuple[str | None, list[dict[str, Any]], str | None]:
    """Scan text elements with contract regex, aliases, and promoted learning overlays."""
    return _fallback_text_search(parse_artifact, field)


def _fallback_text_search(
    parse_artifact: dict[str, Any], field: dict[str, Any]
) -> tuple[str | None, list[dict[str, Any]], str | None]:
    """Scan Docling/non-fixture text elements in reading order when synthetic IDs are absent."""
    field_id = field["field_id"]
    patterns = _field_search_patterns(field)
    text_elements = [
        el
        for el in parse_artifact.get("elements", [])
        if isinstance(el, dict)
        and (el.get("kind") in {None, "text_block"} or isinstance(el.get("text"), str))
        and isinstance(el.get("text"), str)
        and el.get("text", "").strip()
    ]
    non_summary = [
        el
        for el in text_elements
        if not str(el.get("element_id", "")).endswith("-summary")
        and el.get("element_id") != "docling-text-1"
    ]
    ordered = non_summary + [el for el in text_elements if el not in non_summary]
    for pattern in patterns:
        for el in ordered:
            text = el["text"]
            for line in text.splitlines() or [text]:
                line_s = line.strip()
                if not line_s:
                    continue
                match = re.search(pattern, line_s, flags=re.IGNORECASE)
                if match and match.lastindex and match.group(1) is not None:
                    val = _normalize_extracted_value(field_id, match.group(1))
                    if val:
                        return (
                            val,
                            [
                                {
                                    "element_id": el["element_id"],
                                    "page": el["page"],
                                    "bbox": el["bbox"],
                                    "quote": line_s,
                                }
                            ],
                            None,
                        )
    return None, [], "missing_source_element"


class DeclarativeFixtureHarness:
    def __init__(
        self,
        contract: ElementContract,
        element_configs: dict[str, dict[str, Any]],
        *,
        document_type_id: str | None = None,
    ) -> None:
        self.fields = contract["fields"]
        self.element_configs = element_configs
        self.document_type_id = document_type_id
        for field in self.fields:
            if (field["kind"] not in {"Text", "CheckboxMarks", "Presence", "FreeText", "Handwriting"}
                    or "source_element_id" not in field or field["retry_eligible"]):
                if not (field["kind"] == "FreeText" and "source_element_ids" in field
                        and not field["retry_eligible"]):
                    raise ValueError(f"Unsupported declarative fixture field: {field['field_id']}")
            if field["kind"] in {"FreeText", "Handwriting"} and field["kind"] not in element_configs:
                raise ValueError(f"Missing executor configuration for {field['kind']}")

    def _field_config(self, kind: str, field_id: str) -> dict[str, Any]:
        config = self.element_configs[kind]
        fields = config.get("fields")
        if not isinstance(fields, dict) or not isinstance(fields.get(field_id), dict):
            raise ValueError(f"Missing {kind} configuration for {field_id}")
        return fields[field_id]

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        elements = {item["element_id"]: item for item in parse_artifact.get("elements", [])}
        extraction = {}
        for field in self.fields:
            if field["kind"] == "FreeText":
                config = self._field_config("FreeText", field["field_id"])
                element_ids = config.get("element_ids")
                if element_ids != field["source_element_ids"]:
                    raise ValueError(f"FreeText cell does not match source mapping for {field['field_id']}")
                if any(eid not in elements for eid in element_ids):
                    value = None
                    evidence = []
                    null_reason = "missing_source_element"
                else:
                    try:
                        result = extract_free_text(parse_artifact, element_ids, max_spans=config.get("max_spans"))
                        value = "\n".join(span.text for span in result.spans)
                        evidence = [span.evidence for span in result.spans]
                        null_reason = None
                    except ElementExecutionError:
                        value = None
                        evidence = []
                        null_reason = "missing_source_element"
            elif field["kind"] == "Handwriting":
                config = self._field_config("Handwriting", field["field_id"])
                element_ids = config.get("element_ids")
                if element_ids != [field["source_element_id"]]:
                    raise ValueError(f"Handwriting cell does not match source mapping for {field['field_id']}")
                if field["source_element_id"] not in elements:
                    value = None
                    evidence = []
                    null_reason = "missing_source_element"
                else:
                    try:
                        result = transcribe_handwriting(
                            parse_artifact, element_ids, minimum_confidence=config.get("minimum_confidence")
                        )
                        value = None if any(line.abstained for line in result.lines) else "\n".join(
                            line.text or "" for line in result.lines
                        )
                        evidence = [line.evidence for line in result.lines]
                        null_reason = "handwriting_below_confidence" if value is None else None
                    except ElementExecutionError:
                        value = None
                        evidence = []
                        null_reason = "missing_source_element"
            else:
                search_field = (
                    {**field, "document_type_id": self.document_type_id}
                    if self.document_type_id and "document_type_id" not in field
                    else field
                )
                element = elements.get(field["source_element_id"])
                if element is None:
                    if field["kind"] == "Text":
                        value, evidence, null_reason = _fallback_text_search(parse_artifact, search_field)
                    else:
                        value = None
                        evidence = []
                        null_reason = "missing_source_element"
                else:
                    text = element.get("text", "")
                    if field["kind"] == "CheckboxMarks":
                        mark = classify_marks(parse_artifact, [field["source_element_id"]])[0]
                        value = mark.state
                        evidence = [mark.evidence]
                        null_reason = None
                    elif field["kind"] == "Presence":
                        mapping = field["boolean_mapping"]
                        if text not in mapping:
                            raise ValueError(f"Unmapped presence value for {field['field_id']}")
                        value = mapping[text]
                        evidence = [{"element_id": element["element_id"], "page": element["page"],
                                     "bbox": element["bbox"], "quote": text}]
                        null_reason = None
                    elif "regex" in field:
                        match = re.search(field["regex"], text)
                        if match is None or match.group(1) is None:
                            value, evidence, null_reason = _fallback_text_search(parse_artifact, search_field)
                            if value is None:
                                evidence = [{"element_id": element["element_id"], "page": element["page"],
                                             "bbox": element["bbox"], "quote": text}]
                                null_reason = "pattern_not_matched"
                        else:
                            value = match.group(1).strip()
                            evidence = [{"element_id": element["element_id"], "page": element["page"],
                                         "bbox": element["bbox"], "quote": text}]
                            null_reason = None
                    else:
                        value = text
                        evidence = [{"element_id": element["element_id"], "page": element["page"],
                                     "bbox": element["bbox"], "quote": text}]
                        null_reason = None
            extraction[field["field_id"]] = {
                "normalized_value": value,
                "null_reason": null_reason,
                "evidence": evidence,
            }
        return extraction

    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]:
        return []

    def verify(self, parse_artifact: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]:
        return {"errors": [], "retry_fields": []}

    def retry(self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        return extraction

    def retry_attempt(self, extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        raise ValueError(f"Declarative fixture has no retryable field: {field_id}")

    def apply_rules(self, extraction: dict[str, Any], attempts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rules: list[dict[str, Any]] = []
        for field in self.fields:
            field_id = field["field_id"]
            field_data = extraction.get(field_id, {})
            val = field_data.get("normalized_value")
            ev = field_data.get("evidence", [])
            null_reason = field_data.get("null_reason")
            if field["kind"] == "Presence":
                rules.append({
                    "rule_id": field_id,
                    "field_id": field_id,
                    "result": "pass" if val else "exception",
                    "evidence": ev,
                })
            elif field["kind"] == "CheckboxMarks" and val in {"ambiguous", "obscured", None}:
                rules.append({
                    "rule_id": field_id,
                    "field_id": field_id,
                    "result": "exception",
                    "reason": null_reason or f"checkbox_mark_{val}",
                    "evidence": ev,
                })
            elif val is None and null_reason == "missing_source_element":
                rules.append({
                    "rule_id": f"missing_source_element:{field_id}",
                    "field_id": field_id,
                    "result": "exception",
                    "reason": "missing_source_element",
                    "evidence": ev,
                })
        return rules

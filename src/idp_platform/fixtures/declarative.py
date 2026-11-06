"""Deterministic fixture extraction from validated element source mappings."""

from __future__ import annotations

import re
from typing import Any

from idp_platform.contracts.domain import ElementContract
from idp_platform.elements.executors import classify_marks, extract_free_text, transcribe_handwriting


class DeclarativeFixtureHarness:
    def __init__(self, contract: ElementContract, element_configs: dict[str, dict[str, Any]]) -> None:
        self.fields = contract["fields"]
        self.element_configs = element_configs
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
        elements = {item["element_id"]: item for item in parse_artifact["elements"]}
        extraction = {}
        for field in self.fields:
            if field["kind"] == "FreeText":
                config = self._field_config("FreeText", field["field_id"])
                element_ids = config.get("element_ids")
                if element_ids != field["source_element_ids"]:
                    raise ValueError(f"FreeText cell does not match source mapping for {field['field_id']}")
                result = extract_free_text(parse_artifact, element_ids, max_spans=config.get("max_spans"))
                value = "\n".join(span.text for span in result.spans)
                evidence = [span.evidence for span in result.spans]
                null_reason = None
            elif field["kind"] == "Handwriting":
                config = self._field_config("Handwriting", field["field_id"])
                element_ids = config.get("element_ids")
                if element_ids != [field["source_element_id"]]:
                    raise ValueError(f"Handwriting cell does not match source mapping for {field['field_id']}")
                result = transcribe_handwriting(
                    parse_artifact, element_ids, minimum_confidence=config.get("minimum_confidence")
                )
                value = None if any(line.abstained for line in result.lines) else "\n".join(
                    line.text or "" for line in result.lines
                )
                evidence = [line.evidence for line in result.lines]
                null_reason = "handwriting_below_confidence" if value is None else None
            else:
                element = elements[field["source_element_id"]]
                text = element["text"]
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
                        raise ValueError(f"Source text did not match for {field['field_id']}")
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
        return [{"rule_id": field["field_id"], "field_id": field["field_id"],
                 "result": "pass" if extraction[field["field_id"]]["normalized_value"] else "exception",
                 "evidence": extraction[field["field_id"]]["evidence"]}
                for field in self.fields if field["kind"] == "Presence"]

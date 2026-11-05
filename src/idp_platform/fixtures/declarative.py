"""Deterministic fixture extraction from validated element source mappings."""

from __future__ import annotations

import re
from typing import Any

from idp_platform.contracts.domain import ElementContract


class DeclarativeFixtureHarness:
    def __init__(self, contract: ElementContract) -> None:
        self.fields = contract["fields"]
        for field in self.fields:
            if (field["kind"] not in {"Text", "Presence"}
                    or "source_element_id" not in field or field["retry_eligible"]):
                raise ValueError(f"Unsupported declarative fixture field: {field['field_id']}")

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        elements = {item["element_id"]: item for item in parse_artifact["elements"]}
        extraction = {}
        for field in self.fields:
            element = elements[field["source_element_id"]]
            text = element["text"]
            if field["kind"] == "Presence":
                mapping = field["boolean_mapping"]
                if text not in mapping:
                    raise ValueError(f"Unmapped presence value for {field['field_id']}")
                value = mapping[text]
            elif "regex" in field:
                match = re.search(field["regex"], text)
                if match is None or match.group(1) is None:
                    raise ValueError(f"Source text did not match for {field['field_id']}")
                value = match.group(1).strip()
            else:
                value = text
            extraction[field["field_id"]] = {
                "normalized_value": value,
                "null_reason": None,
                "evidence": [{"element_id": element["element_id"], "page": element["page"],
                              "bbox": element["bbox"], "quote": text}],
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

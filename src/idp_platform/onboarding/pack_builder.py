"""Build a declarative draft pack from a confirmed onboarding schema."""

from __future__ import annotations

import re
from typing import Any

_ELEMENT_DIRECTORIES = {
    "Table": "table", "KeyValue": "key_value", "CheckboxMarks": "checkbox_marks",
    "FreeText": "free_text", "Presence": "presence", "Handwriting": "handwriting",
    "Text": "text", "Derived": "derived",
}
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_-]{0,79}$")
_VALUE_TYPES = {"string": "string", "number": "number", "date": "string"}


def _field_regex(label: str) -> str:
    escaped = re.escape(label.strip())
    escaped = escaped.replace(r"\ ", r"\s+")
    return rf"{escaped}\s*[:\-]\s*(.+)"


def build_draft_pack(
    *,
    type_id: str,
    display_name: str,
    sector_id: str,
    version: str,
    fields: list[dict[str, Any]],
    observed_element_kinds: list[str] | None = None,
    salient_terms: list[str] | None = None,
) -> dict[str, Any]:
    if not _IDENTIFIER.fullmatch(type_id):
        raise ValueError(f"Invalid type_id: {type_id!r}")
    if not _IDENTIFIER.fullmatch(sector_id):
        raise ValueError(f"Invalid sector_id: {sector_id!r}")
    schema_fields = []
    contract_fields = []
    seen: set[str] = set()
    for item in fields:
        field_id = str(item.get("field_id") or "").strip()
        label = str(item.get("label") or field_id).strip()
        if not _IDENTIFIER.fullmatch(field_id):
            raise ValueError(f"Invalid field_id: {field_id!r}")
        if field_id in seen:
            continue
        seen.add(field_id)
        definition = str(item.get("definition") or f"{label} on this document type.").strip()
        if not definition:
            raise ValueError(f"Field {field_id} needs a definition")
        value_type = str(item.get("value_type") or "string")
        schema_type = _VALUE_TYPES.get(value_type, "string")
        schema_fields.append({"name": field_id, "type": schema_type})
        contract_fields.append({
            "field_id": field_id,
            "kind": "Text",
            "evidence_required": True,
            "retry_eligible": False,
            "source_element_id": "tenant-unbound",
            "regex": _field_regex(label),
        })
    kinds = [kind for kind in (observed_element_kinds or ["Text"]) if kind in _ELEMENT_DIRECTORIES]
    if "Text" not in kinds:
        kinds = ["Text", *kinds]
    cells: dict[str, Any] = {}
    terms = list(salient_terms or [])
    for kind in kinds:
        cells[kind] = {
            "cell_version": "scaffold-v1",
            "document_type_id": type_id,
            "type_version": version,
            "element_kind": kind,
            "applicability": {"status": "draft", "note": "Onboarded tenant cell; confirm before platform promotion."},
            "guidance": [
                f"{display_name}: how a {kind} element behaves.",
                *(f"{field['name']}: confirmed tenant field." for field in schema_fields[:8]),
                *(f"Salient: {term}" for term in terms[:6]),
            ] or [f"Draft {kind} cell for {type_id}."],
            "approved_evidence_refs": [],
            "executor_config": {},
        }
    return {
        "schema": {"type_id": type_id, "version": version, "fields": schema_fields},
        "element_contract": {"contract_version": "1", "fields": contract_fields},
        "retry_policy": {
            "policy_version": "1",
            "default_max_attempts": 1,
            "field_max_attempts": {},
        },
        "routing_profile": {
            "profile_version": "1",
            "baseline_tier": 0,
            "max_document_budget_units": 8 if schema_fields else 0,
            "field_consequence_class": {field["name"]: "medium" for field in schema_fields},
        },
        "cells": cells,
        "skill_md": (
            f"# {display_name} {version}\n\nTenant-onboarded draft pack for `{type_id}` "
            f"(sector `{sector_id}`).\n\n"
            + "\n".join(
                f"- `{field['name']}`"
                for field in schema_fields
            )
        ),
    }

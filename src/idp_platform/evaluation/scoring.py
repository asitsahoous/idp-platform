"""Independent fixture scoring for field, grounding, completeness, and decisions."""

from __future__ import annotations

from typing import Any


def score_manifest(manifest: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    actual_fields = manifest["extraction"]
    exact = 0
    grounded = 0
    complete = 0
    total = len(expected["fields"])
    per_field: list[dict[str, Any]] = []
    parse_ids = set(manifest.get("parse_element_ids", []))
    for expected_field in expected["fields"]:
        field_id = expected_field["field_id"]
        actual = actual_fields.get(field_id, {})
        expected_value = expected_field.get("normalized_value")
        if field_id == "goods_lines":
            expected_value = expected_field.get("rows")
        actual_value = actual.get("normalized_value")
        exact_match = (
            actual_value == expected_value
            and actual.get("null_reason") == expected_field.get("null_reason")
        )
        if exact_match:
            exact += 1
        expected_evidence = set(expected_field.get("evidence_element_ids", []))
        actual_evidence = {item.get("element_id") for item in actual.get("evidence", [])}
        grounded_match = expected_evidence.issubset(actual_evidence) and all(
            item.get("element_id") in parse_ids for item in actual.get("evidence", [])
        )
        if grounded_match:
            grounded += 1
        complete_match = (
            actual_value is not None or bool(actual.get("null_reason"))
        ) and bool(actual.get("evidence"))
        if complete_match:
            complete += 1
        per_field.append({
            "field_id": field_id,
            "exact_value_match": exact_match,
            "evidence_element_id_agreement": grounded_match,
            "complete": complete_match,
        })

    expected_exceptions = sorted(
        item["field_id"] for item in expected["fields"] if item.get("disposition") == "exception"
    )
    decision_correct = (
        manifest["acceptance_state"] == expected["document_outcome_after_first_pass"]["acceptance_state"]
        and sorted(manifest["exception_fields"]) == expected_exceptions
    )
    expected_exception_set = set(expected_exceptions)
    actual_exception_set = set(manifest.get("exception_fields", []))
    critical_escape = bool(expected_exception_set - actual_exception_set)
    return {
        "evaluation_version": "1",
        "fixture": expected["fixture_for"],
        "metrics": {
            "field_exact_match": {"correct": exact, "total": total, "rate": exact / total if total else None},
            "evidence_element_id_agreement": {
                "matched": grounded,
                "total": total,
                "rate": grounded / total if total else None,
            },
            "field_completeness": {"complete": complete, "total": total, "rate": complete / total if total else None},
            "downstream_decision_correct": decision_correct,
            "exception_detection": {
                "expected": len(expected_exception_set), "observed": len(actual_exception_set),
                "missed": sorted(expected_exception_set - actual_exception_set),
                "spurious": sorted(actual_exception_set - expected_exception_set),
            },
            "critical_escape": {"escaped": critical_escape, "fields": sorted(expected_exception_set - actual_exception_set)},
            "fully_loaded_cost_per_accepted_page": None,
        },
        "grounding_note": (
            "This fixture metric verifies expected element IDs against the supplied parse artifact. "
            "It is not quote, geometry, page-coordinate, or source-hash grounding validation."
        ),
        "cost_note": "Not measured for this fixture run; local compute and labor cost accounting is not wired yet.",
        "per_field": per_field,
    }

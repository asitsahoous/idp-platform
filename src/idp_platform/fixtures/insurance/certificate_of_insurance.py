"""Deterministic second-sector fixture proving the shared graph contract."""

from __future__ import annotations

from typing import Any


def _field(element: dict[str, Any], value: Any) -> dict[str, Any]:
    return {
        "normalized_value": value,
        "null_reason": None if value is not None else "not_present",
        "evidence": [{
            "element_id": element["element_id"], "page": element["page"],
            "bbox": element["bbox"], "quote": element["text"],
        }],
    }


class CertificateOfInsuranceFixtureHarness:
    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        elements = {item["element_id"]: item for item in parse_artifact["elements"]}
        certificate = elements["coi_e01"]
        insured = elements["coi_e02"]
        coverage = elements["coi_e03"]
        return {
            "certificate_number": _field(certificate, certificate["text"].split(":", 1)[1].strip()),
            "insured_name": _field(insured, insured["text"].split(":", 1)[1].strip()),
            "coverage_active": _field(coverage, coverage["text"].split(":", 1)[1].strip().upper() == "ACTIVE"),
        }

    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]:
        return []

    def verify(self, parse_artifact: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]:
        return {"errors": [], "retry_fields": []}

    def retry(self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        return extraction

    def retry_attempt(self, extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        raise ValueError(f"Certificate fixture has no retryable field: {field_id}")

    def apply_rules(self, extraction: dict[str, Any], attempts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        coverage = extraction["coverage_active"]
        return [{
            "rule_id": "coverage_active",
            "field_id": "coverage_active",
            "result": "pass" if coverage["normalized_value"] else "exception",
            "evidence": coverage["evidence"],
        }]

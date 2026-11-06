"""Deterministic, evidence-preserving Letter-of-Credit packet comparisons.

This module deliberately returns review candidates only.  It neither accepts
nor rejects a packet, and it refuses to manufacture a conclusion when a
required extracted value or its evidence is missing.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


class ComparisonInputError(ValueError):
    """A completed document manifest cannot safely support a comparison."""


def _field(extractions: dict[str, dict[str, dict[str, Any]]], document_type: str, field_id: str) -> dict[str, Any]:
    try:
        value = extractions[document_type][field_id]
    except KeyError as exc:
        raise ComparisonInputError(f"Missing comparison field: {document_type}.{field_id}") from exc
    if value.get("normalized_value") is None or not value.get("evidence"):
        raise ComparisonInputError(f"Ungrounded comparison field: {document_type}.{field_id}")
    return value


def _decimal(value: Any, field_name: str) -> Decimal:
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ComparisonInputError(f"Invalid decimal comparison field: {field_name}") from exc
    if not parsed.is_finite():
        raise ComparisonInputError(f"Invalid decimal comparison field: {field_name}")
    return parsed


def _evidence(document_type: str, field_id: str, field: dict[str, Any]) -> dict[str, Any]:
    return {"document_type_id": document_type, "field_id": field_id,
            "normalized_value": field["normalized_value"], "regions": field["evidence"]}


def evaluate_letter_of_credit_comparisons(
    extractions: dict[str, dict[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Return all four declared comparison outcomes in manifest rule order.

    Every outcome holds source-region evidence.  A non-pass outcome is a
    review candidate; this function does not determine a business outcome.
    """
    bill_loading = _field(extractions, "bill_of_lading", "port_of_loading")
    bill_discharge = _field(extractions, "bill_of_lading", "port_of_discharge")
    invoice_loading = _field(extractions, "commercial_invoice", "port_of_loading")
    invoice_discharge = _field(extractions, "commercial_invoice", "port_of_discharge")
    bill_weight = _field(extractions, "bill_of_lading", "gross_weight_kg")
    packing_weight = _field(extractions, "packing_list", "gross_weight_kg")
    certificate_beneficiary = _field(extractions, "certificate_of_origin", "beneficiary_name")
    invoice_beneficiary = _field(extractions, "commercial_invoice", "beneficiary_name")
    insurance_currency = _field(extractions, "insurance_document", "currency")
    insurance_amount = _field(extractions, "insurance_document", "coverage_amount")
    insurance_basis = _field(extractions, "insurance_document", "coverage_basis_percent")
    invoice_currency = _field(extractions, "commercial_invoice", "currency")
    invoice_total = _field(extractions, "commercial_invoice", "invoice_total")

    ports_match = (bill_loading["normalized_value"] == invoice_loading["normalized_value"]
                   and bill_discharge["normalized_value"] == invoice_discharge["normalized_value"])
    weights_match = _decimal(bill_weight["normalized_value"], "bill_of_lading.gross_weight_kg") == _decimal(
        packing_weight["normalized_value"], "packing_list.gross_weight_kg"
    )
    names_match = certificate_beneficiary["normalized_value"] == invoice_beneficiary["normalized_value"]
    required_coverage = _decimal(invoice_total["normalized_value"], "commercial_invoice.invoice_total") * (
        _decimal(insurance_basis["normalized_value"], "insurance_document.coverage_basis_percent") / Decimal("100")
    )
    coverage_match = (insurance_currency["normalized_value"] == invoice_currency["normalized_value"]
                      and _decimal(insurance_amount["normalized_value"], "insurance_document.coverage_amount") >= required_coverage)
    return [
        {"rule_id": "ports_match_credit", "disposition": "PASS" if ports_match else "REVIEW_CANDIDATE",
         "reason_code": None if ports_match else "PORT_VARIANCE", "evidence": [
             _evidence("bill_of_lading", "port_of_loading", bill_loading), _evidence("bill_of_lading", "port_of_discharge", bill_discharge),
             _evidence("commercial_invoice", "port_of_loading", invoice_loading), _evidence("commercial_invoice", "port_of_discharge", invoice_discharge)]},
        {"rule_id": "gross_weight_consistent", "disposition": "PASS" if weights_match else "REVIEW_CANDIDATE",
         "reason_code": None if weights_match else "GROSS_WEIGHT_VARIANCE", "evidence": [
             _evidence("bill_of_lading", "gross_weight_kg", bill_weight), _evidence("packing_list", "gross_weight_kg", packing_weight)]},
        {"rule_id": "beneficiary_name_variance", "disposition": "PASS" if names_match else "REVIEW_CANDIDATE",
         "reason_code": None if names_match else "BENEFICIARY_NAME_VARIANCE", "evidence": [
             _evidence("certificate_of_origin", "beneficiary_name", certificate_beneficiary), _evidence("commercial_invoice", "beneficiary_name", invoice_beneficiary)]},
        {"rule_id": "insurance_coverage_matches_cif", "disposition": "PASS" if coverage_match else "REVIEW_CANDIDATE",
         "reason_code": None if coverage_match else "INSURANCE_COVERAGE_VARIANCE", "evidence": [
             _evidence("insurance_document", "currency", insurance_currency), _evidence("insurance_document", "coverage_amount", insurance_amount),
             _evidence("insurance_document", "coverage_basis_percent", insurance_basis), _evidence("commercial_invoice", "currency", invoice_currency),
             _evidence("commercial_invoice", "invoice_total", invoice_total)],
         "required_coverage": format(required_coverage, ".2f")},
    ]

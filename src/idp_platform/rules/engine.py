"""Declarative cross-document discrepancy evaluation."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from idp_platform.rules.registry import rule_by_id


class ComparisonInputError(ValueError):
    """A completed document manifest cannot safely support a comparison."""


def _parse_ref(ref: str) -> tuple[str, str]:
    if "." not in ref:
        raise ComparisonInputError(f"Invalid field reference: {ref}")
    document_type, field_id = ref.split(".", 1)
    return document_type, field_id


def _field(extractions: dict[str, dict[str, dict[str, Any]]], ref: str) -> dict[str, Any]:
    document_type, field_id = _parse_ref(ref)
    try:
        value = extractions[document_type][field_id]
    except KeyError as exc:
        raise ComparisonInputError(f"Missing comparison field: {ref}") from exc
    if value.get("normalized_value") is None or not value.get("evidence"):
        raise ComparisonInputError(f"Ungrounded comparison field: {ref}")
    return value


def _decimal(value: Any, field_name: str) -> Decimal:
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ComparisonInputError(f"Invalid decimal comparison field: {field_name}") from exc
    if not parsed.is_finite():
        raise ComparisonInputError(f"Invalid decimal comparison field: {field_name}")
    return parsed


def _evidence(ref: str, field: dict[str, Any]) -> dict[str, Any]:
    document_type, field_id = _parse_ref(ref)
    return {
        "document_type_id": document_type,
        "field_id": field_id,
        "field_ref": ref,
        "normalized_value": field["normalized_value"],
        "regions": field["evidence"],
    }


def _eval_check(
    check: dict[str, Any],
    extractions: dict[str, dict[str, dict[str, Any]]],
    *,
    evidence_acc: list[dict[str, Any]],
    extras: dict[str, Any],
) -> bool:
    op = check["op"]
    if op == "and":
        return all(
            _eval_check(sub, extractions, evidence_acc=evidence_acc, extras=extras)
            for sub in check["checks"]
        )
    if op == "eq":
        fields = check["fields"]
        values = []
        for ref in fields:
            field = _field(extractions, ref)
            values.append(field["normalized_value"])
            evidence_acc.append(_evidence(ref, field))
        return len(set(values)) == 1
    if op == "decimal_eq":
        left_ref, right_ref = check["fields"]
        left = _field(extractions, left_ref)
        right = _field(extractions, right_ref)
        evidence_acc.extend([_evidence(left_ref, left), _evidence(right_ref, right)])
        return _decimal(left["normalized_value"], left_ref) == _decimal(right["normalized_value"], right_ref)
    if op == "amount_within_lc_tolerance":
        invoice_total = _field(extractions, check["invoice_total"])
        lc_amount = _field(extractions, check["lc_amount"])
        invoice_currency = _field(extractions, check["invoice_currency"])
        lc_currency = _field(extractions, check["lc_currency"])
        for ref, field in (
            (check["invoice_total"], invoice_total),
            (check["lc_amount"], lc_amount),
            (check["invoice_currency"], invoice_currency),
            (check["lc_currency"], lc_currency),
        ):
            evidence_acc.append(_evidence(ref, field))
        tolerance_field = None
        if check.get("tolerance_percent"):
            try:
                tolerance_field = _field(extractions, check["tolerance_percent"])
                evidence_acc.append(_evidence(check["tolerance_percent"], tolerance_field))
            except ComparisonInputError:
                tolerance_field = None
        inv = _decimal(invoice_total["normalized_value"], check["invoice_total"])
        credit = _decimal(lc_amount["normalized_value"], check["lc_amount"])
        tolerance = Decimal("0")
        if tolerance_field is not None:
            tolerance = _decimal(tolerance_field["normalized_value"], check["tolerance_percent"])
        max_allowed = credit * (Decimal("1") + tolerance / Decimal("100"))
        extras["lc_max_invoice_amount"] = format(max_allowed, ".2f")
        currency_ok = invoice_currency["normalized_value"] == lc_currency["normalized_value"]
        return currency_ok and inv <= max_allowed
    if op == "insurance_min_percent":
        amount = _field(extractions, check["amount"])
        amount_currency = _field(extractions, check["amount_currency"])
        basis = _field(extractions, check["basis_percent"])
        total = _field(extractions, check["of_total"])
        total_currency = _field(extractions, check["total_currency"])
        for ref, field in (
            (check["amount"], amount),
            (check["amount_currency"], amount_currency),
            (check["basis_percent"], basis),
            (check["of_total"], total),
            (check["total_currency"], total_currency),
        ):
            evidence_acc.append(_evidence(ref, field))
        required = _decimal(total["normalized_value"], check["of_total"]) * (
            _decimal(basis["normalized_value"], check["basis_percent"]) / Decimal("100")
        )
        extras["required_coverage"] = format(required, ".2f")
        currency_ok = amount_currency["normalized_value"] == total_currency["normalized_value"]
        if check.get("require_currency_match") and not currency_ok:
            return False
        return _decimal(amount["normalized_value"], check["amount"]) >= required
    raise ComparisonInputError(f"Unsupported check op: {op}")


def evaluate_rule(
    rule: dict[str, Any],
    extractions: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, Any]:
    """Evaluate one catalog rule; return outcome with dual-sided evidence."""
    if rule.get("executable") is False:
        raise ComparisonInputError(
            f"Rule {rule['rule_id']} is not executable: {rule.get('deferred_reason', 'deferred')}"
        )
    evidence: list[dict[str, Any]] = []
    extras: dict[str, Any] = {}
    passed = _eval_check(rule["check"], extractions, evidence_acc=evidence, extras=extras)
    fail = rule["fail"]
    outcome: dict[str, Any] = {
        "rule_id": rule["rule_id"],
        "disposition": "PASS" if passed else "REVIEW_CANDIDATE",
        "reason_code": None if passed else fail["reason_code"],
        "evidence": evidence,
        "standard_refs": rule.get("standard_refs", []),
        "title": rule.get("title"),
    }
    outcome.update(extras)
    return outcome


def evaluate_rulebook_rules(
    catalog: dict[str, Any],
    rule_ids: list[str],
    extractions: dict[str, dict[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Evaluate rules in manifest order."""
    outcomes: list[dict[str, Any]] = []
    for rule_id in rule_ids:
        rule = rule_by_id(catalog, rule_id)
        outcomes.append(evaluate_rule(rule, extractions))
    return outcomes

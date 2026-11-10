"""Cross-document packet comparisons (discrepancy engine entrypoints).

Letter-of-credit checks are defined in the trade finance rule catalog
``ucp_isbp_lc_v1`` (UCP 600 / ISBP 821 citations) and executed by the generic
rule engine.
"""

from __future__ import annotations

from typing import Any

from idp_platform.rules.engine import ComparisonInputError, evaluate_rulebook_rules
from idp_platform.rules.registry import resolve_rule_catalog

_DEFAULT_LC_RULEBOOK = ("trade_finance", "ucp_isbp_lc_v1", "1")
_LC_RULE_ORDER = (
    "beneficiary_matches_lc",
    "invoice_amount_within_lc_tolerance",
    "lc_ports_match_transport",
    "ports_match_credit",
    "gross_weight_consistent",
    "beneficiary_name_variance",
    "insurance_coverage_matches_cif",
)


def evaluate_letter_of_credit_comparisons(
    extractions: dict[str, dict[str, dict[str, Any]]],
    *,
    rulebook_id: str = "ucp_isbp_lc_v1",
    sector_id: str = "trade_finance",
    version: str = "1",
) -> list[dict[str, Any]]:
    """Return LC packet comparison outcomes in manifest rule order."""
    catalog, _ = resolve_rule_catalog(sector_id, rulebook_id, version)
    rule_ids = list(_LC_RULE_ORDER)
    return evaluate_rulebook_rules(catalog, rule_ids, extractions)


__all__ = ["ComparisonInputError", "evaluate_letter_of_credit_comparisons"]

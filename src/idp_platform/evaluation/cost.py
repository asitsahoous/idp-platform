"""Fully loaded cost per accepted page. Rates are inputs; nothing is invented or defaulted."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

_REQUIRED = ("pages_processed", "accepted_pages", "model_cost", "compute_cost", "review_minutes",
             "reviewer_hourly_rate", "overhead_allocation")


def _dec(value: Any) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        return None
    return result if result.is_finite() and result >= 0 else None


def fully_loaded_cost_per_accepted_page(inputs: dict[str, Any] | None) -> dict[str, Any]:
    """Model + compute + reviewer labor + allocated overhead, divided by *accepted* pages.

    Pages that were reviewed, rejected or abandoned still cost money, so they stay in the numerator.
    Any missing/invalid input, or zero accepted pages, yields value=None with the reason (never 0).
    """
    inputs = inputs or {}
    values = {key: _dec(inputs.get(key)) for key in _REQUIRED}
    missing = sorted(key for key, value in values.items() if value is None)
    if missing:
        return {"status": "INCOMPLETE", "value": None, "missing_or_invalid_inputs": missing}
    accepted, processed = values["accepted_pages"], values["pages_processed"]
    if accepted > processed:
        return {"status": "INCOMPLETE", "value": None, "missing_or_invalid_inputs": ["accepted_pages_exceeds_pages_processed"]}
    labor = values["review_minutes"] / Decimal(60) * values["reviewer_hourly_rate"]
    components = {"model": values["model_cost"], "compute": values["compute_cost"], "reviewer_labor": labor,
                  "overhead": values["overhead_allocation"]}
    total = sum(components.values(), Decimal(0))
    if accepted == 0:
        return {"status": "NO_ACCEPTED_PAGES", "value": None, "total_cost": str(total),
                "components": {k: str(v) for k, v in components.items()}}
    return {"status": "MEASURED", "value": str((total / accepted).quantize(Decimal("0.000001"))),
            "total_cost": str(total), "accepted_pages": str(accepted), "pages_processed": str(processed),
            "components": {k: str(v) for k, v in components.items()}}

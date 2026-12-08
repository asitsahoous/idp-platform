"""Provider-neutral raw confidence signals and immutable candidate binding.

Use real provider outputs; never invent unavailable token statistics.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from typing import Any, Iterable, Sequence


@dataclass(frozen=True)
class Candidate:
    """Immutable prediction candidate bound to its exact evidence and attempt."""

    document_id: str
    source_sha256: str
    prediction_id: str
    route: str
    field: str | None
    value: str | None
    state: str
    evidence_start: int | None
    evidence_end: int | None
    quote: str | None
    model_version: str
    prompt_version: str
    attempt: int

    def digest(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def valid_probability(x: Any) -> bool:
    return (
        isinstance(x, (int, float))
        and not isinstance(x, bool)
        and math.isfinite(float(x))
        and 0.0 <= float(x) <= 1.0
    )


def token_signals(logprobs: Sequence[float] | None) -> dict[str, float | int] | None:
    """Extract provider-neutral token statistics from aligned value/class logprobs.

    Returns ``None`` when logprobs are unavailable from the provider.
    Raises ``ValueError`` if provided logprobs are empty, non-finite, or positive.
    """
    if logprobs is None:
        return None
    if isinstance(logprobs, (str, bytes)):
        raise ValueError("invalid aligned log probabilities")
    vals: list[float] = []
    for item in logprobs:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError("invalid aligned log probabilities")
        val = float(item)
        if not math.isfinite(val) or val > 0.0:
            raise ValueError("invalid aligned log probabilities")
        vals.append(val)
    if not vals:
        raise ValueError("invalid aligned log probabilities")
    mean_lp = sum(vals) / len(vals)
    min_lp = min(vals)
    return {
        "token_geomean": float(math.exp(mean_lp)),
        "token_min": float(math.exp(min_lp)),
        "token_count": len(vals),
    }


def verify_quote(candidate: Candidate, source: str) -> bool:
    """Verify candidate quote span against immutable source text bytes."""
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != candidate.source_sha256:
        return False
    a, b = candidate.evidence_start, candidate.evidence_end
    return (
        type(a) is int
        and type(b) is int
        and 0 <= a < b <= len(source)
        and bool(candidate.quote)
        and source[a:b] == candidate.quote
    )


def normalize_value(value: str | None, kind: str) -> Decimal | date | str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("invalid value")
    if kind == "amount":
        v = Decimal(value)
        if not v.is_finite():
            raise ValueError("invalid amount")
        return v
    if kind == "date":
        return date.fromisoformat(value)
    if kind == "reference":
        return value.strip()
    raise ValueError(f"unsupported comparator: {kind}")


def field_correct(
    candidate: Candidate,
    truth_state: str,
    truth_value: str | None,
    truth_class: str,
    kind: str,
) -> bool:
    """Certify usable VALUE only; unresolved and NOT_PRESENT are not auto-accepted."""
    if candidate.route != truth_class or candidate.state != "VALUE" or truth_state != "PRESENT":
        return False
    try:
        norm_pred = normalize_value(candidate.value, kind)
        norm_truth = normalize_value(truth_value, kind)
        return norm_pred is not None and norm_pred == norm_truth
    except (ValueError, InvalidOperation, TypeError):
        return False


def class_correct(candidate: Candidate, truth_class: str, allowed: Iterable[str]) -> bool:
    return candidate.state == "CLASS" and candidate.route in set(allowed) and candidate.route == truth_class


def agreement(candidate: Candidate, other_values: Sequence[str | None] | None, kind: str) -> float | None:
    if not other_values:
        return None
    try:
        v = normalize_value(candidate.value, kind)
    except (ValueError, InvalidOperation):
        return None
    if v is None:
        return None
    matches = 0
    for x in other_values:
        try:
            if normalize_value(x, kind) == v:
                matches += 1
        except (ValueError, InvalidOperation):
            pass
    return matches / len(other_values)


def attach_score(candidate: Candidate, score: float) -> dict[str, Any]:
    if not isinstance(candidate, Candidate):
        raise ValueError("invalid candidate")
    if not valid_probability(score):
        raise ValueError("invalid score")
    return {"candidate_digest": candidate.digest(), "probability": float(score)}


def score_matches(candidate: Candidate, record: Any) -> bool:
    return (
        isinstance(candidate, Candidate)
        and isinstance(record, dict)
        and record.get("candidate_digest") == candidate.digest()
        and valid_probability(record.get("probability"))
    )

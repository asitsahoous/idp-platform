"""Fail-closed local model route selection for evaluation and runtime policy."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Literal

from idp_platform.evaluation.calibration import verify_calibration

RoutingStage = Literal["PARSE", "CLASSIFY", "ELEMENT"]

_TIER_PROFILES: tuple[tuple[int, tuple[str, ...]], ...] = (
    (0, ("deterministic-only", "fixture-v1", "local-marker-rules")),
    (1, ("local-ollama-structured-v1",)),
    (2, ("local-ollama-vision-v1",)),
)
_TIER_COST_UNITS = {0: 0, 1: 1, 2: 4, 3: 20}
_PROFILE_TIER = {profile: tier for tier, profiles in _TIER_PROFILES for profile in profiles}

CONSEQUENCE_THRESHOLDS: dict[str, float] = {
    "high": 0.98,
    "medium": 0.95,
    "low": 0.90,
}


def route_with_calibration(
    *,
    provider: str,
    model: str,
    calibration_digest: str | None,
    confidence: float | None,
    calibration_report: dict[str, Any] | None = None,
    model_profile: str | None = None,
    min_confidence: float | None = None,
    now: datetime | None = None,
) -> str:
    """A bare digest is not calibration: a verified, valid, fresh, model-matched report is required."""
    if provider == "fixture":
        return "fixture"
    if provider != "ollama" or not model or calibration_digest is None or len(calibration_digest) != 64:
        return "REVIEW_REQUIRED"
    if confidence is None or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        return "REVIEW_REQUIRED"
    if min_confidence is not None and confidence < min_confidence:
        return "REVIEW_REQUIRED"
    if calibration_report is None or calibration_report.get("report_sha256") != calibration_digest:
        return "REVIEW_REQUIRED"
    if verify_calibration(
        calibration_report, model_reference=model, model_profile=model_profile, now=now
    ) is not None:
        return "REVIEW_REQUIRED"
    return "CALIBRATED_OLLAMA"


@dataclass(frozen=True, slots=True)
class RoutingProfile:
    """Type-level prior pinned with a domain pack. Default is deterministic Tier 0."""

    profile_version: str = "1"
    baseline_tier: int = 0
    max_document_budget_units: int = 0
    field_consequence_class: tuple[tuple[str, str], ...] = ()


def canonical_routing_profile_dict(value: RoutingProfile | dict[str, Any] | None) -> dict[str, Any] | None:
    """JSON-canonical routing profile for pin checks (tuple fields become lists)."""
    if value is None:
        return None
    payload = asdict(value) if isinstance(value, RoutingProfile) else value
    return json.loads(json.dumps(payload))


@dataclass(frozen=True, slots=True)
class RoutingUnit:
    """One parse, classify, or element execution that may choose a model profile."""

    stage: RoutingStage
    document_id: str
    allowed_model_profiles: tuple[str, ...]
    field_id: str | None = None
    element_kind: str | None = None
    attempt_number: int = 1


@dataclass(frozen=True, slots=True)
class ComplexitySignals:
    """Immutable snapshot of stage-relevant complexity metrics. All-absent is empty."""

    scan_quality_score: float | None = None
    has_native_text_layer: bool | None = None
    classifier_margin: float | None = None
    confidence: float | None = None
    evidence_errors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BudgetState:
    """Remaining document cost units and field attempts. Zero budget stays at Tier 0."""

    remaining_cost_units: int = 0
    remaining_attempts: int = 0


@dataclass(frozen=True, slots=True)
class RouteSelection:
    """Chosen profile, always a member of the unit allow-list (or REVIEW_REQUIRED)."""

    model_profile: str
    tier: int
    estimated_cost_units: int
    reason_code: str


def _profile_tier(profile: str) -> int:
    return _PROFILE_TIER.get(profile, 3)


def _signals_empty(signals: ComplexitySignals) -> bool:
    return (
        signals.scan_quality_score is None
        and signals.has_native_text_layer is None
        and signals.classifier_margin is None
        and signals.confidence is None
        and not signals.evidence_errors
    )


def _select_allowed_profile(allowed: tuple[str, ...], target_tier: int) -> str:
    max_allowed = max(_profile_tier(profile) for profile in allowed)
    min_allowed = min(_profile_tier(profile) for profile in allowed)
    clipped = min(max(target_tier, min_allowed), max_allowed)
    for profile in allowed:
        if _profile_tier(profile) == clipped:
            return profile
    return allowed[0]


def _is_deterministic_unit(unit: RoutingUnit) -> bool:
    allowed = unit.allowed_model_profiles
    return unit.element_kind == "Derived" or allowed == ("deterministic-only",)


def consequence_threshold(type_prior: RoutingProfile, field_id: str | None = None) -> float:
    """Return the required confidence threshold for a field based on its consequence class."""
    if field_id is not None:
        classes = dict(type_prior.field_consequence_class)
        consequence = classes.get(field_id, "medium")
        return CONSEQUENCE_THRESHOLDS.get(consequence, CONSEQUENCE_THRESHOLDS["medium"])
    return CONSEQUENCE_THRESHOLDS["medium"]


def signals_from_parse_artifact(parse_artifact: dict[str, Any]) -> ComplexitySignals:
    """Extract optional parse/scan complexity signals without inventing values on fixtures."""
    raw = parse_artifact.get("scan_signals")
    if not isinstance(raw, dict):
        return ComplexitySignals()
    scan_quality = raw.get("scan_quality_score")
    has_text = raw.get("has_native_text_layer")
    margin = raw.get("classifier_margin")
    return ComplexitySignals(
        scan_quality_score=(
            float(scan_quality)
            if isinstance(scan_quality, (int, float)) and not isinstance(scan_quality, bool)
            else None
        ),
        has_native_text_layer=has_text if isinstance(has_text, bool) else None,
        classifier_margin=(
            float(margin)
            if isinstance(margin, (int, float)) and not isinstance(margin, bool)
            else None
        ),
    )


def _escalation_reason(
    unit: RoutingUnit,
    signals: ComplexitySignals,
    type_prior: RoutingProfile,
) -> str | None:
    if signals.evidence_errors:
        return "escalated_verify_failure"
    threshold = consequence_threshold(type_prior, unit.field_id)
    if signals.confidence is not None and signals.confidence < threshold:
        return "escalated_low_confidence"
    if unit.attempt_number > 1:
        return "escalated_retry_attempt"
    return None


def route(
    unit: RoutingUnit,
    signals: ComplexitySignals,
    type_prior: RoutingProfile,
    remaining_budget: BudgetState,
) -> RouteSelection:
    """Pick the cheapest allowed profile. Never grants acceptance authority.

    Empty signals or a zero remaining budget default to Tier 0 on initial selection.
    On verification failure, sub-threshold confidence, or retry attempts, non-deterministic
    units escalate one tier within ``allowed_model_profiles`` while ``remaining_budget``
    allows; otherwise they route to ``REVIEW_REQUIRED``. Derived / deterministic-only
    units never escalate to a model. This function does not consult calibration.
    """
    allowed = tuple(profile for profile in unit.allowed_model_profiles if isinstance(profile, str) and profile)
    if not allowed:
        return RouteSelection("REVIEW_REQUIRED", 4, 0, "empty_allow_list")
    if _is_deterministic_unit(unit) and "deterministic-only" in allowed:
        return RouteSelection("deterministic-only", 0, 0, "deterministic_only")

    escalation_reason = _escalation_reason(unit, signals, type_prior)
    if escalation_reason is not None:
        if remaining_budget.remaining_attempts <= 0:
            return RouteSelection("REVIEW_REQUIRED", 4, 0, "attempt_ceiling_reached")
        if remaining_budget.remaining_cost_units <= 0:
            return RouteSelection("REVIEW_REQUIRED", 4, 0, "budget_ceiling_reached")
        step = max(1, unit.attempt_number - 1)
        target_tier = type_prior.baseline_tier + step
        candidates = [profile for profile in allowed if _profile_tier(profile) >= target_tier]
        if not candidates:
            return RouteSelection("REVIEW_REQUIRED", 4, 0, "allow_list_exhausted")
        tier = min(_profile_tier(profile) for profile in candidates)
        profile = next(profile for profile in candidates if _profile_tier(profile) == tier)
        cost = _TIER_COST_UNITS[tier]
        if cost > remaining_budget.remaining_cost_units:
            return RouteSelection("REVIEW_REQUIRED", 4, 0, "budget_ceiling_reached")
        return RouteSelection(profile, tier, cost, escalation_reason)

    if remaining_budget.remaining_cost_units <= 0:
        target_tier, reason_code = 0, "budget_ceiling_reached"
    elif _signals_empty(signals):
        target_tier, reason_code = 0, "default_tier_0"
    else:
        target_tier = type_prior.baseline_tier
        reason_code = "baseline_tier_selected"
        if (
            (signals.scan_quality_score is not None and signals.scan_quality_score < 0.70)
            or signals.has_native_text_layer is False
        ) and target_tier < 1:
            target_tier = 1
            reason_code = "scan_quality_bump"
        max_allowed = max(_profile_tier(profile) for profile in allowed)
        if target_tier > max_allowed:
            reason_code = "allow_list_intersection"
            target_tier = max_allowed
    profile = _select_allowed_profile(allowed, target_tier)
    tier = _profile_tier(profile)
    cost = _TIER_COST_UNITS[tier]
    if cost > remaining_budget.remaining_cost_units:
        tier0 = [candidate for candidate in allowed if _profile_tier(candidate) == 0]
        if tier0:
            return RouteSelection(tier0[0], 0, 0, "budget_ceiling_reached")
        return RouteSelection("REVIEW_REQUIRED", 4, 0, "budget_ceiling_reached")
    return RouteSelection(profile, tier, cost, reason_code)

"""Fail-closed local model route selection for evaluation and runtime policy."""
from __future__ import annotations

from dataclasses import dataclass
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


def route_with_calibration(*, provider: str, model: str, calibration_digest: str | None, confidence: float | None,
                           calibration_report: dict[str, Any] | None = None, now: datetime | None = None) -> str:
    """A bare digest is not calibration: a verified, valid, fresh, model-matched report is required."""
    if provider == "fixture":
        return "fixture"
    if provider != "ollama" or not model or calibration_digest is None or len(calibration_digest) != 64:
        return "REVIEW_REQUIRED"
    if confidence is None or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        return "REVIEW_REQUIRED"
    if calibration_report is None or calibration_report.get("report_sha256") != calibration_digest:
        return "REVIEW_REQUIRED"
    if verify_calibration(calibration_report, model_reference=model, now=now) is not None:
        return "REVIEW_REQUIRED"
    return "CALIBRATED_OLLAMA"


@dataclass(frozen=True, slots=True)
class RoutingProfile:
    """Type-level prior pinned with a domain pack. Default is deterministic Tier 0."""

    profile_version: str = "1"
    baseline_tier: int = 0
    max_document_budget_units: int = 0
    field_consequence_class: tuple[tuple[str, str], ...] = ()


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


def route(
    unit: RoutingUnit,
    signals: ComplexitySignals,
    type_prior: RoutingProfile,
    remaining_budget: BudgetState,
) -> RouteSelection:
    """Pick the cheapest allowed profile. Never grants acceptance authority.

    Empty signals or a zero remaining budget default to Tier 0. A type prior cannot
    lift a unit above its ``allowed_model_profiles``. Derived / deterministic-only
    units stay on ``deterministic-only``. This function does not consult calibration.
    """
    allowed = tuple(profile for profile in unit.allowed_model_profiles if isinstance(profile, str) and profile)
    if not allowed:
        return RouteSelection("REVIEW_REQUIRED", 4, 0, "empty_allow_list")
    if _is_deterministic_unit(unit) and "deterministic-only" in allowed:
        return RouteSelection("deterministic-only", 0, 0, "deterministic_only")
    if remaining_budget.remaining_cost_units <= 0:
        target_tier, reason_code = 0, "budget_ceiling_reached"
    elif _signals_empty(signals):
        target_tier, reason_code = 0, "default_tier_0"
    else:
        target_tier = type_prior.baseline_tier
        max_allowed = max(_profile_tier(profile) for profile in allowed)
        reason_code = "allow_list_intersection" if target_tier > max_allowed else "baseline_tier_selected"
        target_tier = min(target_tier, max_allowed)
    profile = _select_allowed_profile(allowed, target_tier)
    tier = _profile_tier(profile)
    return RouteSelection(profile, tier, _TIER_COST_UNITS[tier], reason_code)

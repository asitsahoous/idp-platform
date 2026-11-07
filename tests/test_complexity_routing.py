from __future__ import annotations

import unittest

from idp_platform.domains.registry import resolve_domain_binding, resolve_routing_profile
from idp_platform.evaluation.routing import (
    BudgetState,
    ComplexitySignals,
    RouteSelection,
    RoutingProfile,
    RoutingUnit,
    route,
    route_with_calibration,
)


def _unit(*, kind: str = "Text", allowed: tuple[str, ...] = ("fixture-v1", "local-ollama-structured-v1")) -> RoutingUnit:
    return RoutingUnit("ELEMENT", "doc-1", allowed, "field_a", kind, 1)


def _prior(tier: int = 0, budget: int = 10) -> RoutingProfile:
    return RoutingProfile("1", tier, budget)


def _budget(units: int = 10) -> BudgetState:
    return BudgetState(units, 2)


def _signals(*, occupied: bool = False) -> ComplexitySignals:
    if occupied:
        return ComplexitySignals(scan_quality_score=0.4, classifier_margin=0.0)
    return ComplexitySignals()


class ComplexityRoutingTests(unittest.TestCase):
    def test_empty_signals_default_to_tier_0(self) -> None:
        selection = route(_unit(), _signals(), _prior(2), _budget(10))
        self.assertEqual(selection.model_profile, "fixture-v1")
        self.assertEqual(selection.tier, 0)
        self.assertEqual(selection.reason_code, "default_tier_0")
        self.assertNotEqual(selection.model_profile, "CALIBRATED_OLLAMA")

    def test_allow_list_intersection_clips_type_prior(self) -> None:
        selection = route(_unit(), _signals(occupied=True), _prior(2), _budget(10))
        self.assertEqual(selection.model_profile, "local-ollama-structured-v1")
        self.assertEqual(selection.tier, 1)
        self.assertEqual(selection.reason_code, "allow_list_intersection")
        self.assertNotIn("local-ollama-vision-v1", _unit().allowed_model_profiles)

    def test_derived_stays_deterministic_when_type_prior_is_higher(self) -> None:
        unit = _unit(kind="Derived", allowed=("deterministic-only",))
        selection = route(unit, _signals(occupied=True), _prior(2), _budget(10))
        self.assertEqual(selection, RouteSelection("deterministic-only", 0, 0, "deterministic_only"))

    def test_budget_zero_forces_tier_0(self) -> None:
        selection = route(_unit(), _signals(occupied=True), _prior(2), _budget(0))
        self.assertEqual(selection.model_profile, "fixture-v1")
        self.assertEqual(selection.tier, 0)
        self.assertEqual(selection.reason_code, "budget_ceiling_reached")

    def test_type_prior_cannot_exceed_allow_list(self) -> None:
        allowed = ("fixture-v1", "local-ollama-structured-v1")
        selection = route(_unit(allowed=allowed), _signals(occupied=True), _prior(3), _budget(10))
        self.assertIn(selection.model_profile, allowed)
        self.assertLessEqual(selection.tier, 1)
        self.assertNotEqual(selection.model_profile, "local-ollama-vision-v1")

    def test_registered_bindings_default_to_deterministic_tier_0(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        self.assertEqual(binding.routing_profile_filename, "routing_profile.json")
        profile = resolve_routing_profile(binding)
        self.assertEqual(profile, RoutingProfile("1", 0, 0, ()))
        self.assertEqual(resolve_routing_profile(resolve_domain_binding("insurance", "certificate_of_insurance", "v1")).baseline_tier, 0)

    def test_selector_does_not_replace_the_trust_gate(self) -> None:
        selection = route(_unit(), _signals(), RoutingProfile(), BudgetState())
        self.assertEqual(selection.tier, 0)
        self.assertEqual(route_with_calibration(provider="fixture", model="unused", calibration_digest=None, confidence=None), "fixture")
        self.assertEqual(
            route_with_calibration(provider="ollama", model="local", calibration_digest="c" * 64, confidence=0.99),
            "REVIEW_REQUIRED",
        )


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import unittest

from idp_platform.contracts.base import AcceptanceState
from idp_platform.domains.registry import (
    domain_pack_path,
    resolve_domain_binding,
    resolve_retry_policy,
    resolve_routing_profile,
    resolve_type_snapshot,
)
from idp_platform.evaluation.calibration import build_calibration_report, verify_calibration
from idp_platform.evaluation.routing import (
    BudgetState,
    ComplexitySignals,
    RouteSelection,
    RoutingProfile,
    RoutingUnit,
    canonical_routing_profile_dict,
    consequence_threshold,
    route,
    route_with_calibration,
)
from idp_platform.providers.domain_harness import create_domain_harness
from idp_platform.providers.model_gateway import ModelRequest, ModelResponse
from idp_platform.runtime.pipeline import build_package_graph, package_recursion_limit


def _unit(
    *,
    kind: str = "Text",
    allowed: tuple[str, ...] = ("fixture-v1", "local-ollama-structured-v1"),
    field_id: str = "field_a",
    attempt: int = 1,
) -> RoutingUnit:
    return RoutingUnit("ELEMENT", "doc-1", allowed, field_id, kind, attempt)


def _prior(
    tier: int = 0,
    budget: int = 10,
    consequences: tuple[tuple[str, str], ...] = (),
) -> RoutingProfile:
    return RoutingProfile("1", tier, budget, consequences)


def _budget(units: int = 10, attempts: int = 2) -> BudgetState:
    return BudgetState(units, attempts)


def _signals(*, occupied: bool = False) -> ComplexitySignals:
    if occupied:
        return ComplexitySignals(scan_quality_score=0.4, classifier_margin=0.0)
    return ComplexitySignals()


def _cal_samples(n: int = 100) -> list[tuple[float, bool]]:
    return [(0.95, (i % 20) != 0) for i in range(n)]


class _RecordingGateway:
    def __init__(self, handler) -> None:
        self._handler = handler
        self.requests: list[ModelRequest] = []

    def invoke(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        return self._handler(request)


def _run_graph_for_binding(
    binding,
    *,
    harness=None,
    parse_artifact: dict | None = None,
    retry_policy: dict | None = None,
    element_contract: dict | None = None,
    routing_profile_dict: dict | None = None,
) -> dict:
    from dataclasses import asdict

    pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
    artifact = parse_artifact or json.loads((pack / binding.fixture_filename).read_text(encoding="utf-8"))
    schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))
    policy = retry_policy or resolve_retry_policy(binding)
    contract = element_contract or binding.element_contract
    snapshot = resolve_type_snapshot(binding.sector_id, binding.document_type_id, binding.version)
    active_harness = harness or create_domain_harness(
        binding, retry_policy=policy, element_contract=contract
    )
    pinned_routing = (
        routing_profile_dict
        if routing_profile_dict is not None
        else asdict(active_harness.routing_profile)
    )
    graph = build_package_graph(active_harness)
    return graph.invoke(
        {
            "run_id": "run-routing-test",
            "type_snapshot": {
                "sector_id": snapshot.sector_id,
                "document_type_id": snapshot.document_type_id,
                "version": snapshot.version,
                "digest": snapshot.digest,
            },
            "execution_context": {
                "retry_policy": policy,
                "element_contract": contract,
                "routing_profile": pinned_routing,
            },
            "parse_artifact": artifact,
            "source_artifact_id": "runs/run-routing-test/parse.json",
            "source_artifact_sha256": "a" * 64,
            "schema": schema,
            "retry_policy": policy,
            "element_contract": contract,
        },
        config={"recursion_limit": package_recursion_limit(schema, policy)},
    )


class ComplexityRoutingTests(unittest.TestCase):
    def test_canonical_routing_profile_dict_matches_jsonb_pins(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        profile = resolve_routing_profile(binding)
        pinned = json.loads(json.dumps(canonical_routing_profile_dict(profile)))
        self.assertEqual(canonical_routing_profile_dict(pinned), canonical_routing_profile_dict(profile))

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

    def test_one_tier_escalation_on_low_confidence_and_verify_failure(self) -> None:
        allowed = ("fixture-v1", "local-ollama-structured-v1", "local-ollama-vision-v1")
        prior = _prior(0, 10, (("field_a", "high"),))
        self.assertEqual(consequence_threshold(prior, "field_a"), 0.98)

        low_conf = route(
            _unit(allowed=allowed, attempt=1),
            ComplexitySignals(confidence=0.92),
            prior,
            _budget(10, 2),
        )
        self.assertEqual(low_conf, RouteSelection("local-ollama-structured-v1", 1, 1, "escalated_low_confidence"))

        verify_fail = route(
            _unit(allowed=allowed, attempt=2),
            ComplexitySignals(evidence_errors=("field_a: evidence quote is missing",)),
            _prior(1, 10),
            _budget(10, 1),
        )
        self.assertEqual(verify_fail, RouteSelection("local-ollama-vision-v1", 2, 4, "escalated_verify_failure"))

    def test_derived_never_escalates_on_retry_or_verify_failure(self) -> None:
        unit = _unit(kind="Derived", allowed=("deterministic-only",), field_id="gross_weight_kg", attempt=2)
        selection = route(
            unit,
            ComplexitySignals(confidence=0.1, evidence_errors=("gross_weight_kg: mismatch",)),
            _prior(2, 50),
            _budget(50, 3),
        )
        self.assertEqual(selection, RouteSelection("deterministic-only", 0, 0, "deterministic_only"))

        bl_binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        harness = create_domain_harness(bl_binding, routing_profile=_prior(2, 50))
        result = _run_graph_for_binding(bl_binding, harness=harness)
        weight_decisions = [
            item for item in result["manifest"]["routing_decisions"] if item["field_id"] == "gross_weight_kg"
        ]
        self.assertEqual(len(weight_decisions), 2)
        self.assertTrue(all(item["model_profile"] == "deterministic-only" for item in weight_decisions))
        self.assertTrue(all(item["tier"] == 0 and item["estimated_cost_units"] == 0 for item in weight_decisions))

    def test_budget_attempt_and_allow_list_caps_route_to_review_required(self) -> None:
        allowed_vision = ("fixture-v1", "local-ollama-structured-v1", "local-ollama-vision-v1")
        # Tier 2 requires 4 cost units; remaining budget of 2 must fail closed to REVIEW_REQUIRED.
        budget_capped = route(
            _unit(allowed=allowed_vision, attempt=2),
            ComplexitySignals(evidence_errors=("field_a: quote mismatch",)),
            _prior(1, 10),
            _budget(2, 1),
        )
        self.assertEqual(budget_capped, RouteSelection("REVIEW_REQUIRED", 4, 0, "budget_ceiling_reached"))

        attempt_capped = route(
            _unit(allowed=allowed_vision, attempt=2),
            ComplexitySignals(evidence_errors=("field_a: quote mismatch",)),
            _prior(0, 10),
            _budget(10, 0),
        )
        self.assertEqual(attempt_capped, RouteSelection("REVIEW_REQUIRED", 4, 0, "attempt_ceiling_reached"))

        # Text allow-list stops at Tier 1; escalating past Tier 1 must never pick an unauthorized Tier 2 model.
        text_only = ("fixture-v1", "local-ollama-structured-v1")
        allow_capped = route(
            _unit(allowed=text_only, attempt=2),
            ComplexitySignals(evidence_errors=("field_a: quote mismatch",)),
            _prior(1, 10),
            _budget(20, 2),
        )
        self.assertEqual(allow_capped, RouteSelection("REVIEW_REQUIRED", 4, 0, "allow_list_exhausted"))

    def test_per_tier_calibration_prevents_cheaper_or_mismatched_tier_from_skipping_trust_gate(self) -> None:
        tier2_report = build_calibration_report(
            _cal_samples(),
            model_reference="ollama:qwen-vision",
            model_profile="local-ollama-vision-v1",
        )
        self.assertIsNone(
            verify_calibration(
                tier2_report,
                model_reference="ollama:qwen-vision",
                model_profile="local-ollama-vision-v1",
            )
        )
        self.assertEqual(
            verify_calibration(
                tier2_report,
                model_reference="ollama:qwen-vision",
                model_profile="local-ollama-structured-v1",
            ),
            "calibration_profile_mismatch",
        )
        # Fail-closed when model_profile is requested but report has no model_profile field.
        unscoped_report = build_calibration_report(
            _cal_samples(),
            model_reference="ollama:qwen-vision",
        )
        self.assertEqual(
            verify_calibration(
                unscoped_report,
                model_reference="ollama:qwen-vision",
                model_profile="local-ollama-vision-v1",
            ),
            "calibration_profile_mismatch",
        )
        self.assertEqual(
            route_with_calibration(
                provider="ollama",
                model="ollama:qwen-vision",
                calibration_digest=unscoped_report["report_sha256"],
                confidence=0.99,
                calibration_report=unscoped_report,
                model_profile="local-ollama-vision-v1",
            ),
            "REVIEW_REQUIRED",
        )
        # Cheaper Tier 1 cannot borrow Tier 2's report or skip calibration.
        self.assertEqual(
            route_with_calibration(
                provider="ollama",
                model="ollama:qwen-vision",
                calibration_digest=tier2_report["report_sha256"],
                confidence=0.99,
                calibration_report=tier2_report,
                model_profile="local-ollama-structured-v1",
            ),
            "REVIEW_REQUIRED",
        )
        # Sub-threshold confidence on a high-consequence field (0.98) fails closed even with a valid report.
        tier1_report = build_calibration_report(
            _cal_samples(),
            model_reference="ollama:qwen-structured",
            model_profile="local-ollama-structured-v1",
        )
        self.assertEqual(
            route_with_calibration(
                provider="ollama",
                model="ollama:qwen-structured",
                calibration_digest=tier1_report["report_sha256"],
                confidence=0.96,
                calibration_report=tier1_report,
                model_profile="local-ollama-structured-v1",
                min_confidence=0.98,
            ),
            "REVIEW_REQUIRED",
        )
        self.assertEqual(
            route_with_calibration(
                provider="ollama",
                model="ollama:qwen-structured",
                calibration_digest=tier1_report["report_sha256"],
                confidence=0.99,
                calibration_report=tier1_report,
                model_profile="local-ollama-structured-v1",
                min_confidence=0.98,
            ),
            "CALIBRATED_OLLAMA",
        )

    def test_wired_harness_and_pipeline_preserve_fixture_path_and_enforce_trust_gate(self) -> None:
        invoice_binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
        default_result = _run_graph_for_binding(invoice_binding)
        self.assertEqual(default_result["acceptance_state"], AcceptanceState.AUTO_ACCEPTED)
        self.assertEqual(default_result["exception_fields"], [])
        self.assertTrue(
            all(item["tier"] == 0 and item["calibration_route"] == "fixture"
                for item in default_result["manifest"]["routing_decisions"])
        )

        # Model-routed execution without calibration must set ModelRequest.model_profile and route to REVIEW_REQUIRED.
        gateway = _RecordingGateway(
            lambda req: ModelResponse(
                request_id=req.request_id,
                model_profile=req.model_profile,
                output={"confidence": 0.99},
                usage={"prompt_eval_count": "10", "eval_count": "5"},
                provider_reference="ollama:qwen-structured",
            )
        )
        uncalibrated_harness = create_domain_harness(
            invoice_binding,
            routing_profile=_prior(1, 20),
            model_gateway=gateway,
        )
        uncalibrated_result = _run_graph_for_binding(invoice_binding, harness=uncalibrated_harness)
        self.assertEqual(len(gateway.requests), 6)
        self.assertTrue(all(req.model_profile == "local-ollama-structured-v1" for req in gateway.requests))
        self.assertTrue(all(bool(req.input.get("source_text")) for req in gateway.requests))
        self.assertTrue(all(bool(req.input.get("source_elements")) for req in gateway.requests))
        self.assertEqual(uncalibrated_result["acceptance_state"], AcceptanceState.PENDING_REVIEW)
        self.assertEqual(
            sorted(r["rule_id"] for r in uncalibrated_result["rules"] if r["rule_id"].startswith("calibration_trust_gate:")),
            [
                "calibration_trust_gate:beneficiary_name",
                "calibration_trust_gate:currency",
                "calibration_trust_gate:invoice_number",
                "calibration_trust_gate:invoice_total",
                "calibration_trust_gate:port_of_discharge",
                "calibration_trust_gate:port_of_loading",
            ],
        )
        self.assertEqual(
            sorted(uncalibrated_result["exception_fields"]),
            [
                "beneficiary_name",
                "currency",
                "invoice_number",
                "invoice_total",
                "port_of_discharge",
                "port_of_loading",
            ],
        )

        # With a valid per-tier calibration report and sufficient confidence, calibrated outputs can auto-accept.
        tier1_report = build_calibration_report(
            _cal_samples(),
            model_reference="ollama:qwen-structured",
            model_profile="local-ollama-structured-v1",
        )
        calibrated_harness = create_domain_harness(
            invoice_binding,
            routing_profile=_prior(1, 20, (("invoice_total", "high"),)),
            model_gateway=gateway,
            calibration_reports={"local-ollama-structured-v1": tier1_report},
        )
        calibrated_result = _run_graph_for_binding(invoice_binding, harness=calibrated_harness)
        self.assertEqual(calibrated_result["acceptance_state"], AcceptanceState.AUTO_ACCEPTED)
        self.assertEqual(calibrated_result["exception_fields"], [])

    def test_pipeline_escalates_on_low_confidence_and_stops_on_budget_cap(self) -> None:
        invoice_binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
        base_contract = invoice_binding.element_contract
        retryable_contract = {
            "contract_version": base_contract["contract_version"],
            "fields": [
                {**field, "retry_eligible": field["field_id"] == "invoice_number"}
                for field in base_contract["fields"]
            ],
        }
        retry_policy = {
            "policy_version": "1",
            "default_max_attempts": 1,
            "field_max_attempts": {"invoice_number": 2},
        }
        tier1_report = build_calibration_report(
            _cal_samples(),
            model_reference="ollama:qwen-structured",
            model_profile="local-ollama-structured-v1",
        )
        gateway = _RecordingGateway(
            lambda req: ModelResponse(
                request_id=req.request_id,
                model_profile=req.model_profile,
                output={"confidence": 0.99 if req.input.get("attempt", 1) > 1 else 0.70},
                usage={"prompt_eval_count": "8", "eval_count": "4"},
                provider_reference="ollama:qwen-structured",
            )
        )
        # Start at Tier 0 with scan_signals absent, then inject low confidence on invoice_number via Tier 0->1 retry.
        pack = domain_pack_path(invoice_binding.sector_id, invoice_binding.document_type_id, invoice_binding.version)
        parse_artifact = json.loads((pack / invoice_binding.fixture_filename).read_text(encoding="utf-8"))
        parse_artifact["scan_signals"] = {"scan_quality_score": 0.85, "has_native_text_layer": True}

        harness = create_domain_harness(
            invoice_binding,
            routing_profile=_prior(0, 5, (("invoice_number", "high"),)),
            retry_policy=retry_policy,
            element_contract=retryable_contract,
            model_gateway=gateway,
            calibration_reports={"local-ollama-structured-v1": tier1_report},
        )
        # Simulate low initial confidence on invoice_number so verify triggers a retry that escalates Tier 0 -> Tier 1.
        orig_extract = harness.extract

        def extract_with_low_conf(doc: dict) -> dict:
            out = orig_extract(doc)
            harness._field_confidences["invoice_number"] = 0.70
            return out

        harness.extract = extract_with_low_conf  # type: ignore[method-assign]
        result = _run_graph_for_binding(
            invoice_binding,
            harness=harness,
            parse_artifact=parse_artifact,
            retry_policy=retry_policy,
            element_contract=retryable_contract,
        )
        self.assertEqual(result["attempt_counts"]["invoice_number"], 2)
        self.assertEqual(len(gateway.requests), 1)
        self.assertEqual(gateway.requests[0].model_profile, "local-ollama-structured-v1")
        inv_decisions = [
            d for d in result["manifest"]["routing_decisions"] if d["field_id"] == "invoice_number"
        ]
        self.assertEqual([d["tier"] for d in inv_decisions], [0, 1])
        self.assertEqual(inv_decisions[-1]["reason_code"], "escalated_low_confidence")
        self.assertEqual(inv_decisions[-1]["calibration_route"], "CALIBRATED_OLLAMA")
        self.assertEqual(result["acceptance_state"], AcceptanceState.AUTO_ACCEPTED)

        # Now repeat with zero budget: escalation hits the budget ceiling and routes to PENDING_REVIEW without calling the model.
        gateway_capped = _RecordingGateway(lambda req: self.fail("Model should not be called when budget is 0"))
        harness_capped = create_domain_harness(
            invoice_binding,
            routing_profile=_prior(0, 0, (("invoice_number", "high"),)),
            retry_policy=retry_policy,
            element_contract=retryable_contract,
            model_gateway=gateway_capped,
        )
        orig_extract_capped = harness_capped.extract

        def extract_with_low_conf_capped(doc: dict) -> dict:
            out = orig_extract_capped(doc)
            harness_capped._field_confidences["invoice_number"] = 0.70
            return out

        harness_capped.extract = extract_with_low_conf_capped  # type: ignore[method-assign]
        capped_result = _run_graph_for_binding(
            invoice_binding,
            harness=harness_capped,
            parse_artifact=parse_artifact,
            retry_policy=retry_policy,
            element_contract=retryable_contract,
        )
        self.assertEqual(len(gateway_capped.requests), 0)
        self.assertEqual(capped_result["acceptance_state"], AcceptanceState.PENDING_REVIEW)
        self.assertIn("invoice_number", capped_result["exception_fields"])

    def test_scan_quality_bump_inside_route_when_baseline_is_tier_0(self) -> None:
        selection = route(
            _unit(),
            ComplexitySignals(scan_quality_score=0.50, has_native_text_layer=False),
            _prior(0, 10),
            _budget(10, 2),
        )
        self.assertEqual(selection.model_profile, "local-ollama-structured-v1")
        self.assertEqual(selection.tier, 1)
        self.assertEqual(selection.reason_code, "scan_quality_bump")

    def test_missing_elements_and_ambiguous_checkbox_route_to_review_without_crashing(self) -> None:
        from pathlib import Path

        samples_dir = Path(__file__).resolve().parents[1] / "samples" / "trade_finance"
        manifest = json.loads((samples_dir / "manifest.json").read_text(encoding="utf-8"))
        for entry in manifest["samples"]:
            binding = resolve_domain_binding(entry["sector_id"], entry["document_type_id"], "v1")
            artifact = json.loads((samples_dir / entry["file"]).read_text(encoding="utf-8"))
            result = _run_graph_for_binding(binding, parse_artifact=artifact)
            if entry["flaw"] == "missing_field":
                self.assertEqual(result["acceptance_state"], AcceptanceState.PENDING_REVIEW)
                self.assertTrue(result["exception_fields"])
            elif entry["flaw"] == "ambiguous_mark":
                self.assertEqual(result["acceptance_state"], AcceptanceState.PENDING_REVIEW)
                self.assertIn("origin_criterion_mark", result["exception_fields"])
            else:
                self.assertEqual(result["acceptance_state"], AcceptanceState.AUTO_ACCEPTED, entry["file"])

    def test_fresh_harness_on_retry_rehydrates_and_merges_routing_decisions(self) -> None:
        bl_binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        pack = domain_pack_path(bl_binding.sector_id, bl_binding.document_type_id, bl_binding.version)
        artifact = json.loads((pack / bl_binding.fixture_filename).read_text(encoding="utf-8"))
        h1 = create_domain_harness(bl_binding, routing_profile=_prior(1, 20))
        ext = h1.extract(artifact)
        initial_decisions = h1.routing_decisions()
        self.assertGreater(len(initial_decisions), 0)

        # Simulate a new worker process creating a fresh harness instance before retry.
        h2 = create_domain_harness(bl_binding, routing_profile=_prior(1, 20))
        h2.restore_state(
            parse_artifact=artifact,
            routing_decisions=initial_decisions,
            attempt_counts={"gross_weight_kg": 1},
            evidence_errors=["gross_weight_kg: footer total is not derived"],
        )
        repaired = h2.retry(artifact, ext, "gross_weight_kg")
        self.assertEqual(repaired["gross_weight_kg"]["normalized_value"], "9903.00")
        merged = h2.routing_decisions()
        self.assertEqual(len(merged), len(initial_decisions) + 1)
        gw_decisions = [d for d in merged if d["field_id"] == "gross_weight_kg"]
        self.assertEqual([d["attempt"] for d in gw_decisions], [1, 2])


if __name__ == "__main__":
    unittest.main()

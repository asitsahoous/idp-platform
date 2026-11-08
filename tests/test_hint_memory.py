from __future__ import annotations

import json
import unittest

from idp_platform.config import Settings
from idp_platform.contracts.base import AcceptanceState
from idp_platform.domains.registry import (
    resolve_domain_binding,
    resolve_routing_profile,
)
from idp_platform.evaluation.runner import compare_fixture_and_local
from idp_platform.providers.domain_harness import create_domain_harness
from idp_platform.providers.model_gateway import ModelRequest, ModelResponse
from idp_platform.runtime.layout_signature import layout_signature
from idp_platform.runtime.prompt_assembly import assemble_prompt_set
from idp_platform.runtime.routing_overlay import overlay_live_model_routing
from idp_platform.storage.hint_repository import EMPTY_HINT_CATALOG_SHA256
from tests.test_complexity_routing import _RecordingGateway, _prior, _run_graph_for_binding


class HintMemoryUnitTests(unittest.TestCase):
    def test_overlay_is_off_by_default_and_pins_one_type_when_enabled(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        packed = resolve_routing_profile(binding)
        self.assertEqual(packed.max_document_budget_units, 0)
        off = overlay_live_model_routing(packed, "bill_of_lading", Settings())
        self.assertEqual(off.max_document_budget_units, 0)
        on = overlay_live_model_routing(
            packed,
            "bill_of_lading",
            Settings(live_model_routing=True, live_model_routing_budget_units=4, live_model_routing_baseline_tier=1),
        )
        self.assertEqual((on.baseline_tier, on.max_document_budget_units), (1, 4))
        other = overlay_live_model_routing(
            packed, "packing_list", Settings(live_model_routing=True, live_model_routing_document_type="bill_of_lading")
        )
        self.assertEqual(other.max_document_budget_units, 0)

    def test_prompt_set_reaches_the_gateway_when_budget_allows(self) -> None:
        binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
        prompt = assemble_prompt_set(binding)
        self.assertIn("Commercial Invoice", prompt.text)
        self.assertEqual(len(prompt.sha256), 64)
        gateway = _RecordingGateway(
            lambda req: ModelResponse(
                request_id=req.request_id,
                model_profile=req.model_profile,
                output={"confidence": 0.99},
                usage={"prompt_eval_count": "1", "eval_count": "1"},
                provider_reference="ollama:test",
            )
        )
        harness = create_domain_harness(
            binding,
            routing_profile=_prior(1, 20),
            model_gateway=gateway,
            system_prompt=prompt.text,
        )
        _run_graph_for_binding(binding, harness=harness)
        self.assertGreater(len(gateway.requests), 0)
        self.assertTrue(all(req.system_prompt == prompt.text for req in gateway.requests))
        self.assertIsInstance(gateway.requests[0], ModelRequest)

    def test_hint_escalates_without_changing_extraction(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        baseline = _run_graph_for_binding(binding)
        hinted = create_domain_harness(binding, hint_field_ids=frozenset({"consignee_name"}))
        result = _run_graph_for_binding(binding, harness=hinted)
        self.assertEqual(result["extraction"], baseline["extraction"])
        self.assertEqual(result["acceptance_state"], AcceptanceState.PENDING_REVIEW)
        self.assertIn("consignee_name", result["exception_fields"])
        self.assertGreaterEqual(len(result["exception_fields"]), len(baseline.get("exception_fields") or []))
        self.assertTrue(
            any("memory hint escalated this field" in error for error in result["evidence_errors"])
        )
        self.assertTrue(
            any(item.get("hint_applied") and item.get("field_id") == "consignee_name"
                for item in result["routing_decisions"])
        )
        self.assertEqual(result["manifest"]["hinted_fields"], ["consignee_name"])

    def test_evaluation_runner_forces_hints_disabled(self) -> None:
        fixture = {"extraction": {}, "parse_element_ids": [], "acceptance_state": "AUTO_ACCEPTED", "exception_fields": []}
        expected = {"fixture_for": "x", "fields": [], "document_outcome_after_first_pass": {"acceptance_state": "AUTO_ACCEPTED"}}
        import hashlib

        result = compare_fixture_and_local(
            suite_id="held-out",
            fixture_manifest=fixture,
            expected=expected,
            configuration={"model": "local"},
        )
        expected_digest = hashlib.sha256(
            json.dumps({"hints_enabled": False, "model": "local"}, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        self.assertEqual(
            result["fixture"]["manifest"]["configuration_pins"]["evaluation_configuration"],
            expected_digest,
        )
        self.assertEqual(layout_signature({"elements": [{"kind": "text_block"}]}), layout_signature({"elements": [{"kind": "text_block", "text": "x"}]}))
        self.assertEqual(len(EMPTY_HINT_CATALOG_SHA256), 64)

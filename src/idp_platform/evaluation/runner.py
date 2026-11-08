"""Reproducible fixture/local-model comparison runner.

An uncalibrated local output is persisted as an attempt but deliberately has
no decision authority: its route is REVIEW_REQUIRED.
"""
from __future__ import annotations
import hashlib
import json
from time import perf_counter
from typing import Any
from uuid import uuid4
from idp_platform.evaluation.attempts import model_attempt
from idp_platform.evaluation.manifest import build_evaluation_manifest
from idp_platform.evaluation.routing import route_with_calibration
from idp_platform.evaluation.scoring import score_manifest
from idp_platform.providers.model_gateway import ModelGateway, ModelRequest

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def compare_fixture_and_local(*, suite_id: str, fixture_manifest: dict[str, Any], expected: dict[str, Any], configuration: dict[str, Any], gateway: ModelGateway | None = None, calibration_digest: str | None = None, confidence: float | None = None, calibration_report: dict[str, Any] | None = None, cost_inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Score the fixture baseline and, optionally, a local Ollama proposal."""
    fixture_hashes={"fixture_manifest": _digest(fixture_manifest), "expected": _digest(expected)}
    configuration = {**configuration, "hints_enabled": False}
    configuration_pins={"evaluation_configuration": _digest(configuration)}
    fixture_eval=build_evaluation_manifest(suite_id=suite_id, fixture_hashes=fixture_hashes, configuration_pins=configuration_pins, route="fixture")
    attempts=[]
    output={"fixture": {"manifest": fixture_eval, "result": score_manifest(fixture_manifest, expected, cost_inputs)}, "local": None}
    if gateway is None: return output
    started=perf_counter()
    try:
        response=gateway.invoke(ModelRequest(request_id=str(uuid4()), idempotency_key=str(uuid4()), model_profile="evaluation-local", prompt_version="evaluation-v1", input={"expected_schema": expected, "fixture_manifest": fixture_manifest}, output_schema={"type":"object"}, system_prompt="Return JSON only. This is an evaluation proposal, not a production decision."))
        route=route_with_calibration(provider="ollama", model=response.provider_reference, calibration_digest=calibration_digest, confidence=confidence, calibration_report=calibration_report)
        attempts.append(model_attempt(provider="ollama", model_reference=response.provider_reference, route=route, latency_ms=int((perf_counter()-started)*1000), usage=response.usage, configuration_pin=configuration_pins["evaluation_configuration"]))
        output["local"]={"route": route, "output": response.output, "attempts": attempts, "decision_authority": "none" if route == "REVIEW_REQUIRED" else "evaluation_only"}
    except Exception as exc:
        output["local"]={"route":"REVIEW_REQUIRED", "error":str(exc), "attempts":attempts, "decision_authority":"none"}
    return output

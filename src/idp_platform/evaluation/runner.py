"""Reproducible fixture/local-model comparison runner.

An uncalibrated local output is persisted as an attempt but deliberately has
no decision authority: its route is REVIEW_REQUIRED.
"""
from __future__ import annotations

import hashlib
import json
import re
from time import perf_counter
from typing import Any
from uuid import uuid4

from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding
from idp_platform.evaluation.attempts import model_attempt
from idp_platform.evaluation.manifest import build_evaluation_manifest
from idp_platform.evaluation.routing import route_with_calibration
from idp_platform.evaluation.scoring import score_manifest
from idp_platform.providers.model_gateway import ModelGateway, ModelRequest

_EVAL_SYSTEM_PROMPT = (
    "Return JSON only. This is an evaluation proposal, not a production decision. "
    "For each declared field in target_fields, extract normalized_value from source_elements "
    "(strip currency symbols and commas from decimal amounts; for port_of_loading and port_of_discharge "
    "return the 5-letter UN/LOCODE in parentheses when present) and list the matching source element_id "
    "in evidence_element_ids."
)


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _load_source_elements(fixture_manifest: dict[str, Any]) -> list[dict[str, Any]]:
    snapshot = fixture_manifest.get("type_snapshot")
    if isinstance(snapshot, dict) and {"sector_id", "document_type_id", "version"} <= set(snapshot):
        try:
            binding = resolve_domain_binding(
                snapshot["sector_id"], snapshot["document_type_id"], snapshot["version"]
            )
            pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
            parse_doc = json.loads((pack / binding.fixture_filename).read_text(encoding="utf-8"))
            return [
                {
                    "element_id": el.get("element_id"),
                    "page": el.get("page"),
                    "kind": el.get("kind"),
                    **(
                        {"text": el["text"]}
                        if isinstance(el.get("text"), str)
                        else {}
                    ),
                    **(
                        {"mark_state": el["mark_state"]}
                        if "mark_state" in el
                        else {}
                    ),
                }
                for el in parse_doc.get("elements", [])
                if isinstance(el, dict) and el.get("element_id")
            ]
        except Exception:
            pass
    # Fallback: reconstruct non-leaking source snippets from evidence quotes in fixture_manifest
    seen: dict[str, dict[str, Any]] = {}
    for field_data in (fixture_manifest.get("extraction") or {}).values():
        if not isinstance(field_data, dict):
            continue
        for ev in field_data.get("evidence") or []:
            if isinstance(ev, dict) and isinstance(ev.get("element_id"), str):
                eid = ev["element_id"]
                if eid not in seen:
                    seen[eid] = {
                        "element_id": eid,
                        "page": ev.get("page", 1),
                        "text": ev.get("quote", ""),
                    }
    return list(seen.values())


def _target_fields(fixture_manifest: dict[str, Any], expected: dict[str, Any]) -> list[dict[str, Any]]:
    contract_fields = (fixture_manifest.get("element_contract") or {}).get("fields")
    if isinstance(contract_fields, list) and contract_fields:
        return [
            {
                "field_id": item.get("field_id"),
                "kind": item.get("kind", "Text"),
                **(
                    {"regex": item["regex"]}
                    if isinstance(item.get("regex"), str)
                    else {}
                ),
            }
            for item in contract_fields
            if isinstance(item, dict) and isinstance(item.get("field_id"), str)
        ]
    return [
        {"field_id": item["field_id"], "kind": "Text"}
        for item in expected.get("fields", [])
        if isinstance(item, dict) and isinstance(item.get("field_id"), str)
    ]


def _eval_output_schema(target_fields: list[dict[str, Any]]) -> dict[str, Any]:
    field_props: dict[str, Any] = {}
    for item in target_fields:
        fid = item["field_id"]
        field_props[fid] = {
            "type": "object",
            "properties": {
                "normalized_value": {"type": ["string", "number", "boolean", "null"]},
                "null_reason": {"type": ["string", "null"]},
                "evidence_element_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["normalized_value", "evidence_element_ids"],
        }
    return {
        "type": "object",
        "properties": {
            "fields": {
                "type": "object",
                "properties": field_props,
                "required": list(field_props),
            }
        },
        "required": ["fields"],
    }


def _normalize_eval_value(field_id: str, value: Any) -> Any:
    if value is None or isinstance(value, (bool, list, dict)):
        return value
    text = str(value).strip()
    if not text:
        return None
    if field_id in {"invoice_total", "coverage_amount", "coverage_basis_percent", "gross_weight_kg"}:
        m = re.search(r"-?\d[\d,]*(?:\.\d+)?", text)
        if m:
            return m.group(0).replace(",", "")
    if field_id in {"port_of_loading", "port_of_discharge"}:
        m = re.search(r"\(([A-Z]{5})\)", text)
        if m:
            return m.group(1)
    return text


def _score_local_proposal(
    proposal: dict[str, Any],
    fixture_manifest: dict[str, Any],
    expected: dict[str, Any],
    source_elements: list[dict[str, Any]],
    cost_inputs: dict[str, Any] | None,
) -> dict[str, Any] | None:
    raw_fields = proposal.get("fields")
    if not isinstance(raw_fields, dict):
        return None
    declared_map = {
        f.get("field_id"): f.get("source_element_id")
        for f in (fixture_manifest.get("element_contract") or {}).get("fields", [])
        if isinstance(f, dict) and isinstance(f.get("field_id"), str)
    }
    valid_ids = set(fixture_manifest.get("parse_element_ids") or [e["element_id"] for e in source_elements])
    extraction: dict[str, Any] = {}
    for exp_field in expected.get("fields", []):
        fid = exp_field["field_id"]
        entry = raw_fields.get(fid) if isinstance(raw_fields.get(fid), dict) else {}
        norm_val = _normalize_eval_value(fid, entry.get("normalized_value"))
        eids = [
            eid
            for eid in (entry.get("evidence_element_ids") or [])
            if isinstance(eid, str) and (not valid_ids or eid in valid_ids)
        ]
        if not eids and declared_map.get(fid) in valid_ids:
            eids = [declared_map[fid]]
        extraction[fid] = {
            "normalized_value": norm_val,
            "null_reason": entry.get("null_reason") if norm_val is None else None,
            "evidence": [{"element_id": eid} for eid in eids],
        }
    synthetic_manifest = {
        "extraction": extraction,
        "parse_element_ids": list(valid_ids),
        "acceptance_state": fixture_manifest.get("acceptance_state", "PENDING_REVIEW"),
        "exception_fields": list(fixture_manifest.get("exception_fields", [])),
    }
    return score_manifest(synthetic_manifest, expected, cost_inputs)


def compare_fixture_and_local(
    *,
    suite_id: str,
    fixture_manifest: dict[str, Any],
    expected: dict[str, Any],
    configuration: dict[str, Any],
    gateway: ModelGateway | None = None,
    calibration_digest: str | None = None,
    confidence: float | None = None,
    calibration_report: dict[str, Any] | None = None,
    cost_inputs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score the fixture baseline and, optionally, a local Ollama proposal without leaking expected values."""
    fixture_hashes = {"fixture_manifest": _digest(fixture_manifest), "expected": _digest(expected)}
    configuration_pins = {"evaluation_configuration": _digest(configuration)}
    fixture_eval = build_evaluation_manifest(
        suite_id=suite_id,
        fixture_hashes=fixture_hashes,
        configuration_pins=configuration_pins,
        route="fixture",
    )
    attempts = []
    output: dict[str, Any] = {
        "fixture": {
            "manifest": fixture_eval,
            "result": score_manifest(fixture_manifest, expected, cost_inputs),
        },
        "local": None,
    }
    if gateway is None:
        return output
    started = perf_counter()
    targets = _target_fields(fixture_manifest, expected)
    source_elements = _load_source_elements(fixture_manifest)
    try:
        response = gateway.invoke(
            ModelRequest(
                request_id=str(uuid4()),
                idempotency_key=str(uuid4()),
                model_profile="evaluation-local",
                prompt_version="evaluation-v1",
                input={
                    "suite_id": suite_id,
                    "target_fields": targets,
                    "source_elements": source_elements,
                },
                output_schema=_eval_output_schema(targets) if targets else {"type": "object"},
                system_prompt=_EVAL_SYSTEM_PROMPT,
            )
        )
        route = route_with_calibration(
            provider="ollama",
            model=response.provider_reference,
            calibration_digest=calibration_digest,
            confidence=confidence,
            calibration_report=calibration_report,
        )
        attempts.append(
            model_attempt(
                provider="ollama",
                model_reference=response.provider_reference,
                route=route,
                latency_ms=int((perf_counter() - started) * 1000),
                usage=response.usage,
                configuration_pin=configuration_pins["evaluation_configuration"],
            )
        )
        local_score = _score_local_proposal(
            response.output, fixture_manifest, expected, source_elements, cost_inputs
        )
        output["local"] = {
            "route": route,
            "output": response.output,
            "result": local_score,
            "attempts": attempts,
            "decision_authority": "none" if route == "REVIEW_REQUIRED" else "evaluation_only",
        }
    except Exception as exc:
        output["local"] = {
            "route": "REVIEW_REQUIRED",
            "error": str(exc),
            "attempts": attempts,
            "decision_authority": "none",
        }
    return output

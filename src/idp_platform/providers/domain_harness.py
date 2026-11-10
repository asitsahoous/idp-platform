"""Static providers and complexity-routing allocator for registered domain harnesses."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import re
from typing import Any

from idp_platform.contracts.domain import DomainHarness, ElementContract, RetryPolicy
from idp_platform.domains.registry import (
    DomainBinding,
    load_element_cell,
    resolve_field_allowed_profiles,
    resolve_retry_policy,
    resolve_routing_profile,
)
from idp_platform.evaluation.routing import (
    BudgetState,
    ComplexitySignals,
    RouteSelection,
    RoutingProfile,
    RoutingUnit,
    consequence_threshold,
    route,
    route_with_calibration,
    signals_from_parse_artifact,
)
from idp_platform.fixtures.declarative import DeclarativeFixtureHarness
from idp_platform.fixtures.trade_finance.bill_of_lading import BillOfLadingFixtureHarness
from idp_platform.fixtures.trade_finance.packing_list import PackingListFixtureHarness
from idp_platform.providers.model_gateway import ModelGateway, ModelRequest


@dataclass(frozen=True, slots=True)
class DocumentRoutingAllocation:
    """Document-level starting tier and cost budget computed by the type allocator."""

    document_id: str
    starting_tier: int
    max_document_budget_units: int
    remaining_cost_units: int
    routing_profile: RoutingProfile
    signals: ComplexitySignals


def _extract_confidence(payload: Mapping[str, Any]) -> float | None:
    for key in ("confidence", "calibrated_confidence", "structure_confidence"):
        value = payload.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    per_line = payload.get("per_line_confidence")
    if isinstance(per_line, list) and per_line and all(
        isinstance(item, (int, float)) and not isinstance(item, bool) for item in per_line
    ):
        return float(min(per_line))
    return None


def _source_elements_for_field(
    parse_artifact: Mapping[str, Any],
    field_decl: Mapping[str, Any],
    extraction: Mapping[str, Any],
) -> tuple[list[str], list[dict[str, Any]]]:
    """Gather source element IDs and payload snippets for a field's ModelRequest."""
    elements = {
        item["element_id"]: item
        for item in parse_artifact.get("elements", [])
        if isinstance(item, dict) and "element_id" in item
    }
    wanted_ids: list[str] = []
    declared_sid = field_decl.get("source_element_id")
    if isinstance(declared_sid, str) and declared_sid in elements:
        wanted_ids.append(declared_sid)
    elif isinstance(field_decl.get("source_element_ids"), list):
        wanted_ids.extend(
            eid
            for eid in field_decl["source_element_ids"]
            if isinstance(eid, str) and eid in elements
        )
    if not wanted_ids:
        prior_ev = (extraction.get(field_decl.get("field_id", ""), {}) or {}).get("evidence", [])
        for region in prior_ev:
            if isinstance(region, dict):
                eid = region.get("element_id")
                if isinstance(eid, str) and eid in elements and eid not in wanted_ids:
                    wanted_ids.append(eid)
    if not wanted_ids:
        kind = field_decl.get("kind")
        if kind == "Table":
            wanted_ids.extend(
                eid for eid, el in elements.items() if el.get("kind") == "table"
            )
        elif kind == "Presence":
            wanted_ids.extend(
                eid
                for eid, el in elements.items()
                if el.get("kind") in {"signature_region", "stamp_region", "mark_region"}
            )
        elif kind == "CheckboxMarks":
            wanted_ids.extend(
                eid for eid, el in elements.items() if el.get("kind") == "mark_region"
            )
        elif kind == "Handwriting":
            wanted_ids.extend(
                eid for eid, el in elements.items() if el.get("kind") == "handwriting_region"
            )
        else:
            non_summary_ids = [
                eid
                for eid, el in elements.items()
                if el.get("kind") == "text_block"
                and not eid.endswith("-summary")
                and eid != "docling-text-1"
            ]
            wanted_ids.extend(non_summary_ids or list(elements.keys()))

    snippets: list[dict[str, Any]] = []
    texts: list[str] = []
    for eid in wanted_ids:
        el = elements.get(eid)
        if el is None:
            continue
        snippet: dict[str, Any] = {
            "element_id": eid,
            "page": el.get("page"),
            "bbox": el.get("bbox"),
            "kind": el.get("kind"),
        }
        if isinstance(el.get("text"), str):
            snippet["text"] = el["text"]
            texts.append(el["text"])
        if isinstance(el.get("rows"), list):
            snippet["rows"] = el["rows"]
            for row in el["rows"]:
                for cell in row.get("cells", []):
                    if isinstance(cell.get("text"), str) and cell["text"]:
                        texts.append(cell["text"])
        if isinstance(el.get("lines"), list):
            snippet["lines"] = el["lines"]
            for line in el["lines"]:
                if isinstance(line.get("text"), str) and line["text"]:
                    texts.append(line["text"])
        if "mark_state" in el:
            snippet["mark_state"] = el["mark_state"]
        snippets.append(snippet)
    return texts, snippets


_MODEL_FIELD_SYSTEM_PROMPT = (
    "You are a deterministic trade-finance document field extractor. "
    "Extract only the requested field_id from source_elements. "
    "Return JSON matching the schema with: "
    "normalized_value (string, boolean, or null; for decimal/amount fields return digits and decimal point without commas or currency symbols; for port_of_loading/port_of_discharge return the 5-letter UN/LOCODE in parentheses if present), "
    "confidence (number between 0.0 and 1.0), "
    "source_element_id (exact element_id from source_elements where the value appears), "
    "and quote (exact verbatim substring from that element's text)."
)

_MODEL_FIELD_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "normalized_value": {"type": ["string", "number", "boolean", "null"]},
        "confidence": {"type": "number"},
        "source_element_id": {"type": ["string", "null"]},
        "quote": {"type": ["string", "null"]},
        "null_reason": {"type": ["string", "null"]},
    },
    "required": ["normalized_value", "confidence", "source_element_id", "quote"],
}

_DECIMAL_FIELD_IDS = frozenset(
    {"invoice_total", "coverage_amount", "coverage_basis_percent", "gross_weight_kg"}
)


def _normalize_model_field_value(field_id: str, raw_val: Any) -> Any:
    if raw_val is None or isinstance(raw_val, (bool, list, dict)):
        return raw_val
    if isinstance(raw_val, (int, float)):
        raw_str = str(raw_val)
    elif isinstance(raw_val, str):
        raw_str = raw_val.strip()
    else:
        return raw_val
    if not raw_str:
        return None
    if field_id in _DECIMAL_FIELD_IDS:
        m = re.search(r"-?\d[\d,]*(?:\.\d+)?", raw_str)
        if m:
            return m.group(0).replace(",", "")
    if field_id in {"port_of_loading", "port_of_discharge"}:
        m = re.search(r"\(([A-Z]{5})\)", raw_str)
        if m:
            return m.group(1)
    return raw_str


def _resolve_grounded_evidence(
    parse_artifact: Mapping[str, Any],
    response_output: Mapping[str, Any],
    normalized_value: Any,
    prior_evidence: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    raw_ev = response_output.get("evidence")
    elements_by_id = {
        el["element_id"]: el
        for el in parse_artifact.get("elements", [])
        if isinstance(el, dict) and isinstance(el.get("element_id"), str)
    }
    if isinstance(raw_ev, list) and raw_ev:
        valid_regions: list[dict[str, Any]] = []
        for reg in raw_ev:
            if not isinstance(reg, dict):
                continue
            eid = reg.get("element_id")
            el = elements_by_id.get(eid) if isinstance(eid, str) else None
            if el is not None:
                el_text = str(el.get("text", "") or "")
                q = str(reg.get("quote") or "").strip()
                if not q or q.casefold() not in el_text.casefold():
                    q = el_text.splitlines()[0].strip() if el_text.strip() else str(normalized_value or "")
                if q:
                    valid_regions.append(
                        {
                            "element_id": el["element_id"],
                            "page": el["page"],
                            "bbox": el["bbox"],
                            "quote": q,
                        }
                    )
        if valid_regions:
            return valid_regions

    src_eid = response_output.get("source_element_id")
    quote_hint = str(response_output.get("quote") or "").strip()
    val_str = str(normalized_value).strip() if normalized_value is not None else ""

    candidate_elements: list[dict[str, Any]] = []
    if isinstance(src_eid, str) and src_eid in elements_by_id:
        candidate_elements.append(elements_by_id[src_eid])
    for el in elements_by_id.values():
        if el not in candidate_elements and el.get("kind") == "text_block":
            candidate_elements.append(el)

    for el in candidate_elements:
        el_text = str(el.get("text", "") or "")
        if not el_text.strip():
            continue
        if quote_hint and quote_hint.casefold() in el_text.casefold():
            return [
                {
                    "element_id": el["element_id"],
                    "page": el["page"],
                    "bbox": el["bbox"],
                    "quote": quote_hint,
                }
            ]
        if val_str and val_str.casefold() in el_text.casefold():
            for line in el_text.splitlines() or [el_text]:
                if val_str.casefold() in line.casefold():
                    return [
                        {
                            "element_id": el["element_id"],
                            "page": el["page"],
                            "bbox": el["bbox"],
                            "quote": line.strip(),
                        }
                    ]
    if isinstance(src_eid, str) and src_eid in elements_by_id:
        el = elements_by_id[src_eid]
        el_text = str(el.get("text", "") or "").strip()
        if el_text:
            return [
                {
                    "element_id": el["element_id"],
                    "page": el["page"],
                    "bbox": el["bbox"],
                    "quote": el_text.splitlines()[0].strip(),
                }
            ]
    return prior_evidence


class RoutedDomainHarness:
    """Document-type allocator and per-element complexity router behind the trust gate."""

    def __init__(
        self,
        binding: DomainBinding,
        delegate: DomainHarness,
        *,
        routing_profile: RoutingProfile,
        retry_policy: RetryPolicy,
        element_contract: ElementContract,
        field_allowed_profiles: dict[str, tuple[str, ...]],
        model_gateway: ModelGateway | None = None,
        calibration_reports: Mapping[str, dict[str, Any]] | None = None,
    ) -> None:
        self.binding = binding
        self.delegate = delegate
        self.routing_profile = routing_profile
        self.retry_policy = retry_policy
        self.element_contract = element_contract
        self.field_allowed_profiles = field_allowed_profiles
        self.model_gateway = model_gateway
        self.calibration_reports = dict(calibration_reports or {})
        self._allocation: DocumentRoutingAllocation | None = None
        self._remaining_cost_units: int = routing_profile.max_document_budget_units
        self._routing_decisions: list[dict[str, Any]] = []
        self._model_attempts: list[dict[str, Any]] = []
        self._field_confidences: dict[str, float] = {}
        self._field_errors: dict[str, list[str]] = {}
        self._attempt_counts: dict[str, int] = {}
        self._exhausted_fields: set[str] = set()

    def allocate(self, parse_artifact: dict[str, Any]) -> DocumentRoutingAllocation:
        """Compute starting tier and per-document budget from the type prior and scan signals."""
        from idp_platform.learning.overlays import current_tenant, overlay_digest_for

        doc_id = str(parse_artifact.get("artifact_id") or "document")
        signals = signals_from_parse_artifact(parse_artifact)
        budget = self.routing_profile.max_document_budget_units
        is_docling_artifact = doc_id.startswith("parse-docling-")
        has_tenant_overlays = bool(overlay_digest_for(current_tenant()))
        if budget <= 0 and self.model_gateway is not None and is_docling_artifact:
            budget = max(len(self.element_contract["fields"]) * 2, 12)
            if has_tenant_overlays:
                starting_tier = self.routing_profile.baseline_tier
            else:
                if (
                    signals.scan_quality_score is None
                    and signals.has_native_text_layer is None
                    and signals.classifier_margin is None
                ):
                    signals = ComplexitySignals(has_native_text_layer=False)
                starting_tier = max(self.routing_profile.baseline_tier, 1)
        elif budget <= 0:
            starting_tier = 0
        else:
            if (
                signals.scan_quality_score is None
                and signals.has_native_text_layer is None
                and signals.classifier_margin is None
                and self.routing_profile.baseline_tier > 0
            ):
                signals = ComplexitySignals(has_native_text_layer=bool(parse_artifact.get("elements")))
            starting_tier = self.routing_profile.baseline_tier
            if (
                (signals.scan_quality_score is not None and signals.scan_quality_score < 0.70)
                or signals.has_native_text_layer is False
            ):
                starting_tier = max(starting_tier, 1)
        effective_profile = RoutingProfile(
            profile_version=self.routing_profile.profile_version,
            baseline_tier=starting_tier,
            max_document_budget_units=budget,
            field_consequence_class=self.routing_profile.field_consequence_class,
        )
        return DocumentRoutingAllocation(
            document_id=doc_id,
            starting_tier=starting_tier,
            max_document_budget_units=budget,
            remaining_cost_units=budget,
            routing_profile=effective_profile,
            signals=signals,
        )

    def allocation(self) -> DocumentRoutingAllocation | None:
        return self._allocation

    def remaining_cost_units(self) -> int:
        return self._remaining_cost_units

    def routing_decisions(self) -> list[dict[str, Any]]:
        return [dict(item) for item in self._routing_decisions]

    def is_field_exhausted(self, field_id: str) -> bool:
        return field_id in self._exhausted_fields

    def restore_state(
        self,
        *,
        parse_artifact: dict[str, Any] | None = None,
        routing_decisions: list[dict[str, Any]] | None = None,
        attempt_counts: Mapping[str, int] | None = None,
        evidence_errors: list[str] | None = None,
    ) -> None:
        """Rehydrate routing state from durable PipelineState across worker restarts or node transitions."""
        if self._allocation is None and parse_artifact is not None:
            self._allocation = self.allocate(parse_artifact)
        if routing_decisions is not None:
            existing_keys = {
                (d.get("field_id"), d.get("attempt")) for d in self._routing_decisions
            }
            for item in routing_decisions:
                key = (item.get("field_id"), item.get("attempt"))
                if key not in existing_keys:
                    self._routing_decisions.append(dict(item))
                    existing_keys.add(key)
            if self._routing_decisions:
                last_after = self._routing_decisions[-1].get("remaining_cost_units_after")
                if isinstance(last_after, int):
                    self._remaining_cost_units = last_after
            for item in self._routing_decisions:
                fid = item.get("field_id")
                if not isinstance(fid, str):
                    continue
                att = item.get("attempt")
                if isinstance(att, int):
                    self._attempt_counts[fid] = max(self._attempt_counts.get(fid, 0), att)
                conf = item.get("confidence")
                if isinstance(conf, (int, float)) and not isinstance(conf, bool):
                    self._field_confidences[fid] = float(conf)
                if item.get("model_profile") == "REVIEW_REQUIRED" or (
                    item.get("provider_reference") == "ollama:unconfigured"
                ):
                    self._exhausted_fields.add(fid)
        if attempt_counts is not None:
            for fid, count in attempt_counts.items():
                if isinstance(fid, str) and isinstance(count, int):
                    self._attempt_counts[fid] = max(self._attempt_counts.get(fid, 0), count)
        if evidence_errors:
            self.record_evidence_errors(list(evidence_errors))

    def record_evidence_errors(self, errors: list[str]) -> None:
        for error in errors:
            if ":" not in error:
                continue
            if " is below consequence threshold " in error:
                continue
            field_id = error.split(":", 1)[0].strip()
            bucket = self._field_errors.setdefault(field_id, [])
            if error not in bucket:
                bucket.append(error)

    def _safe_delegate_extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        try:
            return dict(self.delegate.extract(parse_artifact))
        except Exception:
            return {
                field["field_id"]: {
                    "normalized_value": None,
                    "null_reason": "missing_source_element",
                    "evidence": [],
                }
                for field in self.element_contract["fields"]
            }

    def _safe_delegate_retry(
        self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str
    ) -> dict[str, Any]:
        try:
            return dict(self.delegate.retry(parse_artifact, extraction, field_id))
        except Exception:
            return dict(extraction)

    def _evaluate_selection(
        self,
        *,
        allocation: DocumentRoutingAllocation,
        parse_artifact: dict[str, Any],
        field_decl: Mapping[str, Any],
        field_id: str,
        element_kind: str,
        attempt_number: int,
        allowed: tuple[str, ...],
        selection: RouteSelection,
        budget_before: int,
        extraction: dict[str, Any],
        evidence_errors: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        self._remaining_cost_units = max(0, budget_before - selection.estimated_cost_units)
        calibration_digest: str | None = None
        provider_ref = "none"
        usage: dict[str, str] = {}
        confidence: float | None = None
        min_conf = consequence_threshold(allocation.routing_profile, field_id)

        if selection.model_profile == "REVIEW_REQUIRED":
            self._exhausted_fields.add(field_id)
            calibration_route = "REVIEW_REQUIRED"
        elif selection.tier == 0:
            provider_ref = f"fixture:{selection.model_profile}"
            calibration_route = route_with_calibration(
                provider="fixture",
                model=selection.model_profile,
                calibration_digest=None,
                confidence=None,
            )
        elif self.model_gateway is not None:
            texts, snippets = _source_elements_for_field(parse_artifact, field_decl, extraction)
            request = ModelRequest(
                request_id=f"{allocation.document_id}:{field_id}:{attempt_number}",
                idempotency_key=f"{allocation.document_id}:{field_id}:{attempt_number}:{selection.model_profile}",
                model_profile=selection.model_profile,
                prompt_version=self.binding.prompt_builder_version,
                input={
                    "document_id": allocation.document_id,
                    "field_id": field_id,
                    "element_kind": element_kind,
                    "attempt": attempt_number,
                    "source_text": "\n".join(texts),
                    "source_elements": snippets,
                    "evidence_errors": list(evidence_errors),
                },
                output_schema=_MODEL_FIELD_OUTPUT_SCHEMA,
                system_prompt=_MODEL_FIELD_SYSTEM_PROMPT,
            )
            response = self.model_gateway.invoke(request)
            provider_ref = response.provider_reference
            usage = dict(response.usage)
            confidence = _extract_confidence(response.output)
            if confidence is not None:
                self._field_confidences[field_id] = confidence
            elif field_id in self._field_confidences:
                del self._field_confidences[field_id]
            if "normalized_value" in response.output:
                prior = extraction.get(field_id, {})
                prior_ev = list(prior.get("evidence", []))
                raw_norm = response.output["normalized_value"]
                norm_val = _normalize_model_field_value(field_id, raw_norm)
                if norm_val is None and prior.get("normalized_value") is not None and prior_ev:
                    norm_val = prior["normalized_value"]
                    resolved_ev = prior_ev
                else:
                    resolved_ev = _resolve_grounded_evidence(
                        parse_artifact, response.output, norm_val, prior_ev
                    )
                extraction[field_id] = {
                    "normalized_value": norm_val,
                    "null_reason": response.output.get(
                        "null_reason",
                        None if norm_val is not None else (prior.get("null_reason") or "not_present"),
                    )
                    if norm_val is None
                    else None,
                    "evidence": resolved_ev,
                }
            elif field_id not in extraction:
                extraction[field_id] = {
                    "normalized_value": None,
                    "null_reason": "missing_source_element",
                    "evidence": [],
                }
            report = (
                self.calibration_reports.get(selection.model_profile)
                or self.calibration_reports.get(response.provider_reference)
            )
            calibration_digest = report.get("report_sha256") if isinstance(report, dict) else None
            calibration_route = route_with_calibration(
                provider="ollama",
                model=response.provider_reference,
                calibration_digest=calibration_digest,
                confidence=confidence,
                calibration_report=report,
                model_profile=selection.model_profile,
                min_confidence=min_conf,
            )
            if confidence is not None and confidence >= min_conf:
                self._field_errors.pop(field_id, None)
        else:
            self._exhausted_fields.add(field_id)
            provider_ref = "ollama:unconfigured"
            calibration_route = route_with_calibration(
                provider="ollama",
                model="",
                calibration_digest=None,
                confidence=None,
                model_profile=selection.model_profile,
                min_confidence=min_conf,
            )

        decision = {
            "stage": "ELEMENT",
            "document_id": allocation.document_id,
            "field_id": field_id,
            "element_kind": element_kind,
            "attempt": attempt_number,
            "allowed_model_profiles": list(allowed),
            "model_profile": selection.model_profile,
            "tier": selection.tier,
            "estimated_cost_units": selection.estimated_cost_units,
            "remaining_cost_units_before": budget_before,
            "remaining_cost_units_after": self._remaining_cost_units,
            "reason_code": selection.reason_code,
            "calibration_route": calibration_route,
            "calibration_digest": calibration_digest,
            "provider_reference": provider_ref,
            "confidence": confidence,
            "usage": usage,
        }
        self._routing_decisions.append(decision)
        return decision

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]:
        allocation = self.allocate(parse_artifact)
        self._allocation = allocation
        self._remaining_cost_units = allocation.remaining_cost_units
        self._routing_decisions = []
        self._model_attempts = []
        self._field_confidences = {}
        self._field_errors = {}
        self._attempt_counts = {}
        self._exhausted_fields = set()

        extraction = self._safe_delegate_extract(parse_artifact)
        is_docling_artifact = allocation.document_id.startswith("parse-docling-")
        for field in self.element_contract["fields"]:
            field_id = field["field_id"]
            kind = field["kind"]
            allowed = self.field_allowed_profiles[field_id]
            max_attempts = self.retry_policy["field_max_attempts"].get(
                field_id, self.retry_policy["default_max_attempts"]
            )
            self._attempt_counts[field_id] = 1
            unit = RoutingUnit(
                stage="ELEMENT",
                document_id=allocation.document_id,
                allowed_model_profiles=allowed,
                field_id=field_id,
                element_kind=kind,
                attempt_number=1,
            )
            budget_before = self._remaining_cost_units
            prior_field = extraction.get(field_id) or {}
            tier0_hit = (
                prior_field.get("normalized_value") is not None
                and (not field.get("evidence_required", True) or bool(prior_field.get("evidence")))
            )
            field_signals = allocation.signals
            if (
                not tier0_hit
                and is_docling_artifact
                and self.model_gateway is not None
                and allocation.routing_profile.baseline_tier == 0
                and field_signals.scan_quality_score is None
                and field_signals.has_native_text_layer is None
            ):
                field_signals = ComplexitySignals(has_native_text_layer=False)
            selection = route(
                unit,
                field_signals,
                allocation.routing_profile,
                BudgetState(remaining_cost_units=budget_before, remaining_attempts=max_attempts),
            )
            decision = self._evaluate_selection(
                allocation=allocation,
                parse_artifact=parse_artifact,
                field_decl=field,
                field_id=field_id,
                element_kind=kind,
                attempt_number=1,
                allowed=allowed,
                selection=selection,
                budget_before=budget_before,
                extraction=extraction,
            )
            if decision["tier"] > 0 or decision["model_profile"] == "REVIEW_REQUIRED":
                self._model_attempts.append(
                    {
                        "field_id": field_id,
                        "attempt": 1,
                        "source": "routed_model_extract"
                        if decision["model_profile"] != "REVIEW_REQUIRED"
                        else "routing_review_gate",
                        "value": extraction.get(field_id, {}).get("normalized_value"),
                        "evidence": extraction.get(field_id, {}).get("evidence", []),
                        "outcome": "accepted"
                        if decision["calibration_route"] in {"fixture", "CALIBRATED_OLLAMA"}
                        else "review_required",
                        "reason": decision["reason_code"],
                        "model_profile": decision["model_profile"],
                        "tier": decision["tier"],
                        "estimated_cost_units": decision["estimated_cost_units"],
                        "reason_code": decision["reason_code"],
                        "calibration_route": decision["calibration_route"],
                        "provider_reference": decision["provider_reference"],
                        "usage": decision["usage"],
                    }
                )
        return extraction

    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            base_attempts = [dict(item) for item in self.delegate.initial_attempts(parse_artifact)]
        except Exception:
            base_attempts = []
        decisions_by_field = {
            item["field_id"]: item for item in self._routing_decisions if item["attempt"] == 1
        }
        enriched: list[dict[str, Any]] = []
        seen_fields: set[str] = set()
        for item in base_attempts:
            field_id = item.get("field_id")
            decision = decisions_by_field.get(field_id)
            if decision is not None:
                item = {
                    **item,
                    "model_profile": decision["model_profile"],
                    "tier": decision["tier"],
                    "estimated_cost_units": decision["estimated_cost_units"],
                    "reason_code": decision["reason_code"],
                    "calibration_route": decision["calibration_route"],
                }
            if isinstance(field_id, str):
                seen_fields.add(field_id)
            enriched.append(item)
        for item in self._model_attempts:
            if item["field_id"] not in seen_fields:
                enriched.append(dict(item))
        return enriched

    def verify(self, parse_artifact: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]:
        if self._allocation is None:
            self._allocation = self.allocate(parse_artifact)
        allocation = self._allocation
        base = self.delegate.verify(parse_artifact, extraction)
        errors = list(base["errors"])
        retry_fields = [
            field_id for field_id in base["retry_fields"] if field_id not in self._exhausted_fields
        ]
        self.record_evidence_errors(errors)
        declarations = {field["field_id"]: field for field in self.element_contract["fields"]}
        for field_id, declaration in declarations.items():
            conf = self._field_confidences.get(field_id)
            threshold = consequence_threshold(allocation.routing_profile, field_id)
            if conf is not None and conf < threshold:
                msg = f"{field_id}: confidence {conf:.2f} is below consequence threshold {threshold:.2f}"
                if msg not in errors:
                    errors.append(msg)
                if (
                    declaration["retry_eligible"]
                    and field_id not in retry_fields
                    and field_id not in self._exhausted_fields
                ):
                    retry_fields.append(field_id)
        return {"errors": errors, "retry_fields": retry_fields}

    def retry(self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        if self._allocation is None:
            self._allocation = self.allocate(parse_artifact)
        allocation = self._allocation
        declarations = {field["field_id"]: field for field in self.element_contract["fields"]}
        declaration = declarations[field_id]
        allowed = self.field_allowed_profiles[field_id]
        attempt_number = self._attempt_counts.get(field_id, 1) + 1
        self._attempt_counts[field_id] = attempt_number
        max_attempts = self.retry_policy["field_max_attempts"].get(
            field_id, self.retry_policy["default_max_attempts"]
        )
        remaining_attempts = max(0, max_attempts - (attempt_number - 1))
        field_errors = tuple(self._field_errors.get(field_id, ()))
        field_conf = self._field_confidences.get(field_id)
        retry_signals = ComplexitySignals(
            scan_quality_score=allocation.signals.scan_quality_score,
            has_native_text_layer=allocation.signals.has_native_text_layer,
            classifier_margin=allocation.signals.classifier_margin,
            confidence=field_conf,
            evidence_errors=field_errors,
        )
        unit = RoutingUnit(
            stage="ELEMENT",
            document_id=allocation.document_id,
            allowed_model_profiles=allowed,
            field_id=field_id,
            element_kind=declaration["kind"],
            attempt_number=attempt_number,
        )
        budget_before = self._remaining_cost_units
        selection = route(
            unit,
            retry_signals,
            allocation.routing_profile,
            BudgetState(
                remaining_cost_units=budget_before,
                remaining_attempts=remaining_attempts,
            ),
        )
        updated = self._safe_delegate_retry(parse_artifact, extraction, field_id)
        self._evaluate_selection(
            allocation=allocation,
            parse_artifact=parse_artifact,
            field_decl=declaration,
            field_id=field_id,
            element_kind=declaration["kind"],
            attempt_number=attempt_number,
            allowed=allowed,
            selection=selection,
            budget_before=budget_before,
            extraction=updated,
            evidence_errors=field_errors,
        )
        return updated

    def retry_attempt(self, extraction: dict[str, Any], field_id: str) -> dict[str, Any]:
        decisions = [item for item in self._routing_decisions if item["field_id"] == field_id]
        latest = decisions[-1] if decisions else None
        if latest is not None and (latest["tier"] > 0 or latest["model_profile"] == "REVIEW_REQUIRED"):
            return {
                "field_id": field_id,
                "attempt": latest["attempt"],
                "source": "routed_model_retry"
                if latest["model_profile"] != "REVIEW_REQUIRED"
                else "routing_review_gate",
                "value": extraction.get(field_id, {}).get("normalized_value"),
                "evidence": extraction.get(field_id, {}).get("evidence", []),
                "outcome": "accepted"
                if latest["calibration_route"] in {"fixture", "CALIBRATED_OLLAMA"}
                else "review_required",
                "reason": latest["reason_code"],
                "model_profile": latest["model_profile"],
                "tier": latest["tier"],
                "estimated_cost_units": latest["estimated_cost_units"],
                "reason_code": latest["reason_code"],
                "calibration_route": latest["calibration_route"],
                "provider_reference": latest["provider_reference"],
                "usage": latest["usage"],
            }
        base = dict(self.delegate.retry_attempt(extraction, field_id))
        if latest is not None:
            base.update(
                {
                    "model_profile": latest["model_profile"],
                    "tier": latest["tier"],
                    "estimated_cost_units": latest["estimated_cost_units"],
                    "reason_code": latest["reason_code"],
                    "calibration_route": latest["calibration_route"],
                }
            )
        return base

    def apply_rules(self, extraction: dict[str, Any], attempts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rules = [dict(rule) for rule in self.delegate.apply_rules(extraction, attempts)]
        existing_exceptions = {
            rule["field_id"] for rule in rules if rule.get("result") == "exception"
        }
        latest_by_field: dict[str, dict[str, Any]] = {}
        for decision in self._routing_decisions:
            latest_by_field[decision["field_id"]] = decision
        for field_id, decision in sorted(latest_by_field.items()):
            if (
                decision["calibration_route"] == "REVIEW_REQUIRED"
                or decision["model_profile"] == "REVIEW_REQUIRED"
            ) and field_id not in existing_exceptions:
                rules.append(
                    {
                        "rule_id": f"calibration_trust_gate:{field_id}",
                        "field_id": field_id,
                        "result": "exception",
                        "reason": decision["reason_code"],
                        "evidence": extraction.get(field_id, {}).get("evidence", []),
                    }
                )
        return rules


def _create_base_harness(binding: DomainBinding) -> DomainHarness:
    if binding.harness_id == "trade_finance.bill_of_lading.v1":
        return BillOfLadingFixtureHarness(
            load_element_cell(binding, "Table").executor_config,
            load_element_cell(binding, "Derived").executor_config,
            load_element_cell(binding, "Presence").executor_config,
        )
    if binding.harness_id == "trade_finance.packing_list.v1":
        return PackingListFixtureHarness(
            load_element_cell(binding, "Table").executor_config,
            load_element_cell(binding, "Derived").executor_config,
        )
    if binding.harness_id == "declarative.fixture.v1":
        contract = binding.element_contract
        configs = {
            kind: load_element_cell(binding, kind).executor_config
            for kind in {field["kind"] for field in contract["fields"]}
            if kind in {"FreeText", "Handwriting"}
        }
        return DeclarativeFixtureHarness(
            contract, configs, document_type_id=binding.document_type_id
        )
    raise LookupError(f"Unknown registered domain harness: {binding.harness_id}")


def create_domain_harness(
    binding: DomainBinding,
    *,
    routing_profile: RoutingProfile | None = None,
    retry_policy: RetryPolicy | None = None,
    element_contract: ElementContract | None = None,
    model_gateway: ModelGateway | None = None,
    calibration_reports: Mapping[str, dict[str, Any]] | None = None,
) -> RoutedDomainHarness:
    delegate = _create_base_harness(binding)
    resolved_contract = element_contract or binding.element_contract
    field_allowed = resolve_field_allowed_profiles(binding)
    return RoutedDomainHarness(
        binding,
        delegate,
        routing_profile=routing_profile or resolve_routing_profile(binding),
        retry_policy=retry_policy or resolve_retry_policy(binding),
        element_contract=resolved_contract,
        field_allowed_profiles=field_allowed,
        model_gateway=model_gateway,
        calibration_reports=calibration_reports,
    )

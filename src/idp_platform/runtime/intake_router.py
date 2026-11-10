"""Automatic intake routing: classify sources and resolve executable bindings."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from idp_platform.contracts.packet import StageDisposition
from idp_platform.domains.document_types import classification_markers
from idp_platform.domains.registry import resolve_executable_binding
from idp_platform.runtime.packet_stages import (
    classify,
    extraction_registered,
    page_texts,
)
from idp_platform.runtime.segment_fanout import segments_eligible_for_fanout
from idp_platform.runtime.worker_intake_stages import evaluate_worker_intake_stages


class IntakeRoutingError(ValueError):
    """Classification cannot route to an extractable harness without review."""


@dataclass(frozen=True, slots=True)
class AutomaticIntakeRoute:
    sector_id: str
    document_type_id: str
    type_version: str
    disposition: StageDisposition
    reason_code: str | None
    scores: dict[str, int]
    execution_plan: str
    proposed_segments: tuple[dict[str, Any], ...]


REVIEW_BINDING = ("trade_finance", "unclassified", "v1")


def _review_route(result: Any) -> AutomaticIntakeRoute:
    """Queue UNKNOWN / recognized-only documents as review jobs (Journey D)."""
    return AutomaticIntakeRoute(
        REVIEW_BINDING[0],
        REVIEW_BINDING[1],
        REVIEW_BINDING[2],
        result.disposition,
        result.reason_code,
        result.scores,
        "review_required",
        (),
    )


def _classify_parse_artifact(
    parse_artifact: dict[str, Any], *, tenant_id: str | None = None
) -> AutomaticIntakeRoute:
    from idp_platform.learning.overlays import overlay_markers_for, tenant_scope

    extra_markers = overlay_markers_for(tenant_id)
    candidates = tuple(sorted(set(classification_markers()) | set(extra_markers)))
    texts = page_texts(parse_artifact)
    combined = "\n".join(texts[page] for page in sorted(texts))
    with tenant_scope(tenant_id):
        result = classify(combined, candidates, extra_markers=extra_markers)
    if result.disposition is not StageDisposition.KNOWN or result.document_type_id is None:
        intake = evaluate_worker_intake_stages(
            parse_artifact, pinned_document_type_id=REVIEW_BINDING[1], tenant_id=tenant_id
        )
        if segments_eligible_for_fanout(intake.proposed_segments):
            first_type = intake.proposed_segments[0]["document_type_id"]
            binding = resolve_executable_binding(first_type)
            return AutomaticIntakeRoute(
                binding.sector_id,
                binding.document_type_id,
                binding.version,
                StageDisposition.KNOWN,
                "multiple_document_boundaries_detected",
                result.scores,
                "segment_fanout",
                intake.proposed_segments,
            )
        return _review_route(result)
    from idp_platform.domains.registry import registered_document_types

    if result.document_type_id not in registered_document_types():
        if extraction_registered(result.document_type_id, tenant_id=tenant_id):
            return AutomaticIntakeRoute(
                "general",
                result.document_type_id,
                "v1",
                result.disposition,
                result.reason_code,
                result.scores,
                "single_extraction",
                (),
            )
        return _review_route(result)
    if not extraction_registered(result.document_type_id, tenant_id=tenant_id):
        return _review_route(result)
    binding = resolve_executable_binding(result.document_type_id)
    intake = evaluate_worker_intake_stages(
        parse_artifact, pinned_document_type_id=result.document_type_id, tenant_id=tenant_id
    )
    segment_fanout = segments_eligible_for_fanout(intake.proposed_segments)
    return AutomaticIntakeRoute(
        binding.sector_id,
        binding.document_type_id,
        binding.version,
        result.disposition,
        result.reason_code,
        result.scores,
        "segment_fanout" if segment_fanout else "single_extraction",
        intake.proposed_segments if segment_fanout else (),
    )


def route_automatic_intake(
    *, media_type: str, content: bytes, tenant_id: str | None = None
) -> tuple[AutomaticIntakeRoute, dict[str, Any] | None]:
    """Return an extractable binding after classification, or raise IntakeRoutingError."""
    parse_sources = {"application/vnd.idp.parse+json", "application/json"}
    binary_sources = {"application/pdf", "image/png", "image/jpeg", "image/tiff"}
    if media_type in parse_sources:
        parse_artifact = json.loads(content)
        if not isinstance(parse_artifact, dict):
            raise IntakeRoutingError("Saved parse artifact must be a JSON object")
        return _classify_parse_artifact(parse_artifact, tenant_id=tenant_id), parse_artifact
    if media_type in binary_sources:
        from idp_platform.contracts.base import ArtifactRef
        from idp_platform.providers.parser_gateway import DoclingSandboxParser

        digest = __import__("hashlib").sha256(content).hexdigest()
        ref = ArtifactRef(
            artifact_id=f"intake/{digest[:16]}",
            sha256=digest,
            media_type=media_type,
            byte_length=len(content),
        )
        parse_artifact = DoclingSandboxParser().parse(ref, content)
        return _classify_parse_artifact(parse_artifact, tenant_id=tenant_id), parse_artifact
    raise IntakeRoutingError("Unsupported media type for automatic intake")

"""Deterministic local classifier and splitter (M3 execution).

Both are advisory evidence producers over a verified parse artifact: no model call,
no network, no document transfer. They fail closed. A type is selected only on
sufficient, unambiguous marker evidence; anything else is UNKNOWN or AMBIGUOUS and can
never make a packet ready. A page range is confirmed only when no internal document
boundary is detected; otherwise the splitter proposes segments for an operator or a
re-registration, and the stage record stays unresolved.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from idp_platform.contracts.packet import DocumentStage, DocumentStageSubmission, StageDisposition

CLASSIFIER_VERSION = "marker-rules/1"
MIN_EVIDENCE = 2

# Discriminating labels per document type. These live outside the type packs so pinned
# type digests (and golden fixtures) are untouched.
MARKERS: dict[str, tuple[str, ...]] = {
    "certificate_of_insurance": (r"certificate number", r"coverage status", r"\binsured\b", r"claims require notice"),
    "bill_of_lading": (r"bill of lading", r"b/l no", r"notify party", r"\bvessel\b", r"\bconsignee\b"),
    "certificate_of_origin": (r"country of origin", r"certificate no", r"origin criterion", r"\bexporter\b"),
    "commercial_invoice": (r"invoice no", r"invoice total", r"\bseller\b"),
    "insurance_document": (r"sum insured", r"coverage basis", r"\binsurer\b", r"policy / certificate no"),
    "packing_list": (r"packing list", r"\bbeneficiary\b", r"gross weight", r"\bcartons?\b"),
    # The sixth core trade document (the credit itself). Recognised for routing and review only: it has no
    # extraction pack, so nothing can be extracted or accepted from it (see extraction_registered).
    "documentary_credit": (r"documentary credit", r"\bapplicant\b", r"expiry date", r"credit amount", r"\bmt\s?700\b", r"irrevocable"),
}


def extraction_registered(document_type_id: str | None) -> bool:
    """True only when an executable domain binding exists. Classification alone never implies extraction."""
    from idp_platform.domains.registry import registered_document_types

    return document_type_id in registered_document_types()


def page_texts(parse_artifact: dict[str, Any]) -> dict[int, str]:
    """Collect text per page from text blocks and handwriting lines; coordinates are ignored."""
    pages: dict[int, list[str]] = {page["page_number"]: [] for page in parse_artifact.get("pages", [])}
    for element in parse_artifact.get("elements", []):
        bucket = pages.setdefault(element.get("page"), [])
        if isinstance(element.get("text"), str):
            bucket.append(element["text"])
        for line in element.get("lines", []) or []:
            if isinstance(line.get("text"), str):
                bucket.append(line["text"])
    return {number: "\n".join(parts).lower() for number, parts in pages.items()}


def _scores(text: str, candidates: tuple[str, ...]) -> dict[str, int]:
    return {type_id: sum(1 for marker in MARKERS.get(type_id, ()) if re.search(marker, text)) for type_id in candidates}


@dataclass(frozen=True)
class Classification:
    disposition: StageDisposition
    document_type_id: str | None
    candidates: tuple[str, ...]
    reason_code: str | None
    scores: dict[str, int]


def classify(text: str, candidates: tuple[str, ...]) -> Classification:
    scores = _scores(text, candidates)
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    top = ranked[0][1] if ranked else 0
    tied = tuple(type_id for type_id, score in ranked if score == top and score > 0)
    if top >= MIN_EVIDENCE and len(tied) == 1:
        runner_up = ranked[1][1] if len(ranked) > 1 else 0
        if top > runner_up:
            return Classification(StageDisposition.KNOWN, ranked[0][0], (), None, scores)
    contenders = tuple(type_id for type_id, score in ranked if score > 0 and score >= max(1, top - 1))[:3]
    if len(contenders) >= 2:
        return Classification(StageDisposition.AMBIGUOUS, None, contenders, "competing_type_evidence", scores)
    return Classification(StageDisposition.UNKNOWN, None, (), "insufficient_type_evidence", scores)


def split_pages(texts: dict[int, str], candidates: tuple[str, ...]) -> tuple[list[dict[str, Any]], str | None]:
    """Propose contiguous segments. A page opens a new document only on KNOWN evidence of a type;
    pages without evidence continue the current document. Returns (segments, failure_reason)."""
    segments: list[dict[str, Any]] = []
    for number in sorted(texts):
        result = classify(texts[number], candidates)
        if result.disposition == StageDisposition.AMBIGUOUS:
            return segments, "ambiguous_boundary_page"
        starts = result.disposition == StageDisposition.KNOWN
        if starts and (not segments or segments[-1]["document_type_id"] != result.document_type_id):
            segments.append({"document_type_id": result.document_type_id, "pages": [number]})
        elif segments:
            segments[-1]["pages"].append(number)
        else:
            return segments, "leading_page_without_type_evidence"
    return segments, (None if segments else "no_pages")


def _provenance(parse_artifact: dict[str, Any], detail: dict[str, Any]) -> dict[str, object]:
    return {"provider": "local-marker-rules", "version": CLASSIFIER_VERSION,
            "parse_artifact_id": parse_artifact.get("artifact_id"), "source_sha256": parse_artifact.get("source_sha256"),
            "model_call": False, **detail}


def _key(stage: str, packet_document_id: UUID, parse_artifact: dict[str, Any], candidates: tuple[str, ...], pages: tuple[int, ...]) -> str:
    material = json.dumps([stage, str(packet_document_id), parse_artifact.get("source_sha256"), sorted(candidates), pages,
                           CLASSIFIER_VERSION], sort_keys=True)
    return f"{stage.lower()}-{hashlib.sha256(material.encode()).hexdigest()[:40]}"


def execute_stages(repository: Any, *, tenant_id: str, packet_id: UUID, packet_document_id: UUID,
                   parse_artifact: dict[str, Any], original_pages: tuple[int, ...],
                   candidates: tuple[str, ...]) -> dict[str, Any]:
    """Classify, then confirm segmentation, appending both stage records idempotently."""
    texts = {page: text for page, text in page_texts(parse_artifact).items() if page in set(original_pages)}
    classification = classify("\n".join(texts[page] for page in sorted(texts)), candidates)
    class_result = repository.record_document_stage(DocumentStageSubmission(
        tenant_id=tenant_id, packet_id=packet_id, packet_document_id=packet_document_id,
        idempotency_key=_key("CLASSIFICATION", packet_document_id, parse_artifact, candidates, original_pages),
        stage=DocumentStage.CLASSIFICATION, disposition=classification.disposition,
        provenance=_provenance(parse_artifact, {"scores": classification.scores}),
        reason_code=classification.reason_code, document_type_id=classification.document_type_id,
        candidate_document_types=classification.candidates))
    segments, failure = split_pages(texts, candidates)
    single = failure is None and len(segments) == 1 and tuple(segments[0]["pages"]) == tuple(sorted(original_pages))
    if single:
        seg = dict(disposition=StageDisposition.KNOWN, resolved_pages=tuple(sorted(original_pages)), reason_code=None)
    else:
        seg = dict(disposition=StageDisposition.UNKNOWN, resolved_pages=(),
                   reason_code=failure or "multiple_document_boundaries_detected")
    seg_result = repository.record_document_stage(DocumentStageSubmission(
        tenant_id=tenant_id, packet_id=packet_id, packet_document_id=packet_document_id,
        idempotency_key=_key("SEGMENTATION", packet_document_id, parse_artifact, candidates, original_pages),
        stage=DocumentStage.SEGMENTATION, provenance=_provenance(parse_artifact, {"proposed_segments": segments}), **seg))
    return {"classification": classification, "classification_record": class_result.stage_record_id,
            "segmentation_confirmed": single, "proposed_segments": segments,
            "segmentation_record": seg_result.stage_record_id}

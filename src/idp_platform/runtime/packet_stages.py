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
from idp_platform.domains.document_types import classification_markers

CLASSIFIER_VERSION = "marker-rules/2"
MIN_EVIDENCE = 2

# Discriminating labels per document type. These live outside the type packs (in the
# `domains.document_types` taxonomy registry) so pinned type digests and golden fixtures are
# untouched, and the recognizable universe can grow by adding one registry entry. A type may
# be classified without being extractable: `extraction_registered` gates extraction on an
# actual executable binding, so newly recognized types route to review until onboarded.
MARKERS: dict[str, tuple[str, ...]] = classification_markers()


def extraction_registered(document_type_id: str | None, tenant_id: str | None = None) -> bool:
    """True only when an executable domain binding exists. Classification alone never implies extraction."""
    from idp_platform.domains.registry import registered_document_types
    from idp_platform.learning.overlays import REGISTRY, current_tenant

    if document_type_id in registered_document_types():
        return True
    return REGISTRY.is_extractable(tenant_id if tenant_id is not None else current_tenant(), document_type_id)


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


def _merged_markers(extra_markers: dict[str, tuple[str, ...]] | None = None) -> dict[str, tuple[str, ...]]:
    if not extra_markers:
        return MARKERS
    merged = {key: tuple(value) for key, value in MARKERS.items()}
    for type_id, markers in extra_markers.items():
        merged[type_id] = tuple(dict.fromkeys((*merged.get(type_id, ()), *markers)))
    return merged


def _scores(
    text: str,
    candidates: tuple[str, ...],
    markers: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, int]:
    table = markers or MARKERS
    return {type_id: sum(1 for marker in table.get(type_id, ()) if re.search(marker, text)) for type_id in candidates}


@dataclass(frozen=True)
class Classification:
    disposition: StageDisposition
    document_type_id: str | None
    candidates: tuple[str, ...]
    reason_code: str | None
    scores: dict[str, int]


def classify(
    text: str,
    candidates: tuple[str, ...],
    extra_markers: dict[str, tuple[str, ...]] | None = None,
) -> Classification:
    scores = _scores(text, candidates, _merged_markers(extra_markers))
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


# Parse-artifact element "kind" -> platform ElementKind, for onboarding hints only.
_ELEMENT_KIND_MAP = {
    "text_block": "Text", "table": "Table", "mark_region": "CheckboxMarks",
    "handwriting_region": "Handwriting", "signature_region": "Presence", "stamp_region": "Presence",
}
_STOPWORDS = frozenset(
    "the a an of to and or for in on at by with no is are be this that from as per it will shall any "
    "page date name number no address total amount value".split()
)


def observed_element_kinds(parse_artifact: dict[str, Any]) -> tuple[str, ...]:
    """Platform element kinds present in a parse artifact (a hint for onboarding a new type)."""
    seen: list[str] = []
    for element in parse_artifact.get("elements", []):
        mapped = _ELEMENT_KIND_MAP.get(element.get("kind"))
        if mapped and mapped not in seen:
            seen.append(mapped)
    return tuple(seen)


def _salient_terms(text: str, limit: int = 8) -> list[str]:
    counts: dict[str, int] = {}
    for token in re.findall(r"[a-z][a-z/&.-]{2,}", text.lower()):
        if token in _STOPWORDS:
            continue
        counts[token] = counts.get(token, 0) + 1
    return [term for term, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def propose_document_type(parse_artifact: dict[str, Any], classification: "Classification") -> dict[str, Any] | None:
    """Turn an unresolved classification into a reviewable new-document-type onboarding proposal.

    Returns ``None`` when the document already classified to a known type. Otherwise it captures
    what a human (or later a model) needs to onboard the type: the observed element kinds, the
    salient vocabulary, and any competing recognized candidates. This is advisory evidence only;
    it never creates a type, moves a pin, or lets anything be extracted.
    """
    if classification.disposition == StageDisposition.KNOWN:
        return None
    from idp_platform.runtime.type_onboarding import infer_document_title, suggest_type_markers

    texts = page_texts(parse_artifact)
    joined = "\n".join(texts[number] for number in sorted(texts))
    lines: list[str] = []
    for number in sorted(texts):
        lines.extend(line for line in texts[number].splitlines() if line.strip())
    type_id, display_name = infer_document_title(lines)
    salient = _salient_terms(joined)
    return {
        "disposition": classification.disposition.value,
        "reason_code": classification.reason_code,
        "observed_element_kinds": list(observed_element_kinds(parse_artifact)),
        "salient_terms": salient,
        "proposed_type_id": type_id,
        "proposed_display_name": display_name,
        "suggested_markers": list(suggest_type_markers(joined, type_id, display_name)),
        "competing_candidates": list(classification.candidates),
        "classifier_version": CLASSIFIER_VERSION,
        "parse_artifact_id": parse_artifact.get("artifact_id"),
        "source_sha256": parse_artifact.get("source_sha256"),
        "stack": "non_identified_idp",
        "runtime_mutation": "none",
    }


def best_effort_extraction(
    parse_artifact: dict[str, Any],
    *,
    model_gateway: Any | None = None,
) -> dict[str, Any]:
    """Generic Non-Identified stack: proposed fields plus reading-order text, never auto-accepted."""
    from idp_platform.runtime.onboarding_field_proposal import propose_fields_from_parse

    texts = page_texts(parse_artifact)
    pages = parse_artifact.get("pages") or []
    elements = parse_artifact.get("elements") or []
    reading_order = "\n\n".join(texts[number] for number in sorted(texts) if texts.get(number))
    proposed_fields, source = propose_fields_from_parse(parse_artifact, model_gateway=model_gateway)
    return {
        "stack": "non_identified_idp",
        "acceptance_state": "REVIEW_REQUIRED",
        "page_count": len(pages),
        "element_count": len(elements),
        "observed_element_kinds": list(observed_element_kinds(parse_artifact)),
        "reading_order_text": reading_order[:20000],
        "proposed_fields": proposed_fields,
        "field_proposal_source": source,
        "auto_accepted": False,
    }


def split_pages(
    texts: dict[int, str],
    candidates: tuple[str, ...],
    extra_markers: dict[str, tuple[str, ...]] | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Propose contiguous segments. A page opens a new document only on KNOWN evidence of a type;
    pages without evidence continue the current document. Returns (segments, failure_reason)."""
    segments: list[dict[str, Any]] = []
    for number in sorted(texts):
        result = classify(texts[number], candidates, extra_markers=extra_markers)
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


def evaluate_packet_split_gates(
    pages: tuple[int, ...] | list[int],
    segments: list[dict[str, Any]],
    *,
    declared_page_counts: dict[int, int] | None = None,
    claimant_ids: dict[int, str] | None = None,
) -> dict[str, Any]:
    """P0-04A all-or-review hard zero-gates for packet-level page-stream splitting.

    Every gate must pass for ``SPLIT_PACKET``; any violation fails closed to ``REVIEW_REQUIRED``.
    """
    failed_gates: list[str] = []
    expected_pages = sorted(pages)
    if not expected_pages or not segments:
        failed_gates.append("empty_packet_or_segments")
        return {
            "passed": False,
            "disposition": "REVIEW_REQUIRED",
            "failed_gates": failed_gates,
        }

    assigned: list[int] = []
    for idx, seg in enumerate(segments):
        seg_pages = list(seg.get("pages", []))
        if not seg_pages:
            failed_gates.append(f"empty_segment:{idx}")
            continue
        if seg_pages != sorted(seg_pages) or any(
            seg_pages[i + 1] != seg_pages[i] + 1 for i in range(len(seg_pages) - 1)
        ):
            failed_gates.append(f"non_contiguous_segment:{idx}")
        assigned.extend(seg_pages)

        if declared_page_counts:
            declared = [
                declared_page_counts[p]
                for p in seg_pages
                if p in declared_page_counts and declared_page_counts[p] is not None
            ]
            if declared and any(d != len(seg_pages) for d in declared):
                failed_gates.append(f"declared_page_count_mismatch:{idx}")

        if claimant_ids:
            seg_claimants = {
                claimant_ids[p].strip()
                for p in seg_pages
                if p in claimant_ids and claimant_ids[p] and claimant_ids[p].strip()
            }
            if len(seg_claimants) > 1:
                failed_gates.append(f"mixed_claimant_coherence:{idx}")

    if len(assigned) != len(set(assigned)):
        failed_gates.append("duplicate_page_assignment")
    if sorted(set(assigned)) != expected_pages:
        failed_gates.append("incomplete_or_extra_page_coverage")

    passed = not failed_gates
    return {
        "passed": passed,
        "disposition": "SPLIT_PACKET" if passed else "REVIEW_REQUIRED",
        "failed_gates": failed_gates,
    }


def _provenance(parse_artifact: dict[str, Any], detail: dict[str, Any]) -> dict[str, object]:
    return {"provider": "local-marker-rules", "version": CLASSIFIER_VERSION,
            "parse_artifact_id": parse_artifact.get("artifact_id"), "source_sha256": parse_artifact.get("source_sha256"),
            "model_call": False, **detail}


def _key(stage: str, packet_document_id: UUID, parse_artifact: dict[str, Any], candidates: tuple[str, ...],
         pages: tuple[int, ...], overlay_digest: str = "") -> str:
    payload = [stage, str(packet_document_id), parse_artifact.get("source_sha256"), sorted(candidates), pages,
               CLASSIFIER_VERSION]
    if overlay_digest:
        payload.append(overlay_digest)
    material = json.dumps(payload, sort_keys=True)
    return f"{stage.lower()}-{hashlib.sha256(material.encode()).hexdigest()[:40]}"


def execute_stages(repository: Any, *, tenant_id: str, packet_id: UUID, packet_document_id: UUID,
                   parse_artifact: dict[str, Any], original_pages: tuple[int, ...],
                   candidates: tuple[str, ...]) -> dict[str, Any]:
    """Classify, then confirm segmentation, appending both stage records idempotently."""
    from idp_platform.learning.overlays import overlay_digest_for, overlay_markers_for, tenant_scope

    extra_markers = overlay_markers_for(tenant_id)
    overlay_digest = overlay_digest_for(tenant_id)
    if extra_markers:
        candidates = tuple(sorted(set(candidates) | set(extra_markers)))
    texts = {page: text for page, text in page_texts(parse_artifact).items() if page in set(original_pages)}
    with tenant_scope(tenant_id):
        classification = classify(
            "\n".join(texts[page] for page in sorted(texts)), candidates, extra_markers=extra_markers
        )
    class_result = repository.record_document_stage(DocumentStageSubmission(
        tenant_id=tenant_id, packet_id=packet_id, packet_document_id=packet_document_id,
        idempotency_key=_key(
            "CLASSIFICATION", packet_document_id, parse_artifact, candidates, original_pages, overlay_digest
        ),
        stage=DocumentStage.CLASSIFICATION, disposition=classification.disposition,
        provenance=_provenance(parse_artifact, {"scores": classification.scores, "overlay_digest": overlay_digest}),
        reason_code=classification.reason_code, document_type_id=classification.document_type_id,
        candidate_document_types=classification.candidates))
    segments, failure = split_pages(texts, candidates, extra_markers=extra_markers)
    single = failure is None and len(segments) == 1 and tuple(segments[0]["pages"]) == tuple(sorted(original_pages))
    if single:
        seg = dict(disposition=StageDisposition.KNOWN, resolved_pages=tuple(sorted(original_pages)), reason_code=None)
    else:
        seg = dict(disposition=StageDisposition.UNKNOWN, resolved_pages=(),
                   reason_code=failure or "multiple_document_boundaries_detected")
    seg_result = repository.record_document_stage(DocumentStageSubmission(
        tenant_id=tenant_id, packet_id=packet_id, packet_document_id=packet_document_id,
        idempotency_key=_key(
            "SEGMENTATION", packet_document_id, parse_artifact, candidates, original_pages, overlay_digest
        ),
        stage=DocumentStage.SEGMENTATION, provenance=_provenance(parse_artifact, {"proposed_segments": segments}), **seg))
    return {"classification": classification, "classification_record": class_result.stage_record_id,
            "segmentation_confirmed": single, "proposed_segments": segments,
            "segmentation_record": seg_result.stage_record_id}

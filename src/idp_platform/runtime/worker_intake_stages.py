"""Worker-side classify and split over the canonical parse artifact."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from idp_platform.contracts.packet import StageDisposition
from idp_platform.domains.document_types import classification_markers
from idp_platform.runtime.packet_stages import classify, page_texts, split_pages


@dataclass(frozen=True, slots=True)
class WorkerIntakeStageOutcome:
    segmentation_confirmed: bool
    classification_disposition: StageDisposition
    classification_document_type_id: str | None
    classification_reason_code: str | None
    classification_candidates: tuple[str, ...]
    pinned_type_matches: bool
    proposed_segments: tuple[dict[str, Any], ...]
    segmentation_reason_code: str | None


def _sorted_pages(parse_artifact: dict[str, Any]) -> tuple[int, ...]:
    pages = [page["page_number"] for page in parse_artifact.get("pages", []) if isinstance(page.get("page_number"), int)]
    return tuple(sorted(set(pages))) if pages else (1,)


def evaluate_worker_intake_stages(
    parse_artifact: dict[str, Any], *, pinned_document_type_id: str, tenant_id: str | None = None
) -> WorkerIntakeStageOutcome:
    from idp_platform.learning.overlays import overlay_markers_for, tenant_scope

    extra_markers = overlay_markers_for(tenant_id)
    candidates = tuple(sorted(set(classification_markers()) | set(extra_markers)))
    pages = _sorted_pages(parse_artifact)
    texts = page_texts(parse_artifact)
    scoped = {page: texts[page] for page in pages if page in texts}
    with tenant_scope(tenant_id):
        classification = classify(
            "\n".join(scoped[page] for page in pages if page in scoped),
            candidates,
            extra_markers=extra_markers,
        )
        segments, failure = split_pages(scoped, candidates, extra_markers=extra_markers)
    single = (
        failure is None
        and len(segments) == 1
        and tuple(segments[0]["pages"]) == pages
    )
    pinned_matches = (
        classification.disposition == StageDisposition.KNOWN
        and classification.document_type_id == pinned_document_type_id
    )
    seg_reason = failure if failure else (None if single else "multiple_document_boundaries_detected")
    return WorkerIntakeStageOutcome(
        segmentation_confirmed=single and classification.disposition == StageDisposition.KNOWN,
        classification_disposition=classification.disposition,
        classification_document_type_id=classification.document_type_id,
        classification_reason_code=classification.reason_code,
        classification_candidates=classification.candidates,
        pinned_type_matches=pinned_matches,
        proposed_segments=tuple(segments),
        segmentation_reason_code=seg_reason,
    )


def record_worker_intake_stages(
    repository: Any,
    *,
    run_id: UUID,
    fencing_token: UUID,
    generation: int,
    parse_artifact: dict[str, Any],
    pinned_document_type_id: str,
    tenant_id: str | None = None,
) -> WorkerIntakeStageOutcome:
    """Append durable classify/split evidence before extraction when not already recorded."""
    if repository.event_exists(run_id, "WORKER_SEGMENTATION_RECORDED"):
        return evaluate_worker_intake_stages(
            parse_artifact, pinned_document_type_id=pinned_document_type_id, tenant_id=tenant_id
        )
    outcome = evaluate_worker_intake_stages(
        parse_artifact, pinned_document_type_id=pinned_document_type_id, tenant_id=tenant_id
    )
    repository.append_fenced_event(
        run_id,
        fencing_token,
        generation,
        "WORKER_CLASSIFICATION_RECORDED",
        {
            "disposition": outcome.classification_disposition.value,
            "document_type_id": outcome.classification_document_type_id,
            "reason_code": outcome.classification_reason_code,
            "candidates": list(outcome.classification_candidates),
            "pinned_document_type_id": pinned_document_type_id,
            "pinned_type_matches": outcome.pinned_type_matches,
        },
    )
    repository.append_fenced_event(
        run_id,
        fencing_token,
        generation,
        "WORKER_SEGMENTATION_RECORDED",
        {
            "disposition": StageDisposition.KNOWN.value
            if outcome.segmentation_confirmed
            else StageDisposition.UNKNOWN.value,
            "reason_code": outcome.segmentation_reason_code,
            "proposed_segments": [dict(item) for item in outcome.proposed_segments],
            "segmentation_confirmed": outcome.segmentation_confirmed,
        },
    )
    return outcome

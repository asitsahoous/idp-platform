"""Append-only, evidence-addressed M4 field-review contracts."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class FieldReviewAction(StrEnum):
    ACCEPT = "ACCEPT"
    CORRECT = "CORRECT"
    ABSTAIN = "ABSTAIN"
    ESCALATE = "ESCALATE"
    MISSING = "MISSING"
    AMBIGUOUS = "AMBIGUOUS"
    UNSUPPORTED = "UNSUPPORTED"


class ReasonCode(StrEnum):
    """Controlled review taxonomy. UNSURE is the only reason needing no confirmation."""

    OCR_ERROR = "OCR_ERROR"
    WRONG_REGION = "WRONG_REGION"
    MISSING_IN_SOURCE = "MISSING_IN_SOURCE"
    ILLEGIBLE = "ILLEGIBLE"
    AMBIGUOUS_SOURCE = "AMBIGUOUS_SOURCE"
    UNSUPPORTED_LAYOUT = "UNSUPPORTED_LAYOUT"
    PARSER_ERROR = "PARSER_ERROR"
    RULE_DISAGREEMENT = "RULE_DISAGREEMENT"
    CORRECT_AS_EXTRACTED = "CORRECT_AS_EXTRACTED"
    UNSURE = "UNSURE"


def suggest_reason_code(action: "FieldReviewAction", *, has_annotation: bool, value_changed: bool) -> ReasonCode:
    """Deterministic suggestion shown to the reviewer; it is never applied unconfirmed."""
    if action is FieldReviewAction.ACCEPT:
        return ReasonCode.CORRECT_AS_EXTRACTED
    if action is FieldReviewAction.MISSING:
        return ReasonCode.MISSING_IN_SOURCE
    if action is FieldReviewAction.AMBIGUOUS:
        return ReasonCode.AMBIGUOUS_SOURCE
    if action is FieldReviewAction.UNSUPPORTED:
        return ReasonCode.UNSUPPORTED_LAYOUT
    if action is FieldReviewAction.CORRECT:
        if has_annotation and not value_changed:
            return ReasonCode.WRONG_REGION
        return ReasonCode.OCR_ERROR
    return ReasonCode.UNSURE


@dataclass(frozen=True, slots=True)
class EvidenceAnnotation:
    """A bounded box a reviewer drew; it becomes a new, separate evidence region."""

    page: int
    page_width: int
    page_height: int
    bbox: tuple[float, float, float, float]
    kind: str = "ADD"
    adjusts_region_index: int | None = None

    def __post_init__(self) -> None:
        for name in ("page", "page_width", "page_height"):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= 2_147_483_647:
                raise ValueError(f"annotation {name} must be a positive integer")
        if self.page_width > 100_000 or self.page_height > 100_000:
            raise ValueError("annotation page dimensions are unreasonably large")
        if len(self.bbox) != 4 or any(
            type(v) not in (int, float) or v != v or v in (float("inf"), float("-inf")) for v in self.bbox
        ):
            raise ValueError("annotation bbox must be four finite numbers")
        x0, y0, x1, y1 = self.bbox
        if not (0 <= x0 < x1 <= self.page_width and 0 <= y0 < y1 <= self.page_height):
            raise ValueError("annotation bbox must be non-empty and inside the page")
        if (x1 - x0) < 2 or (y1 - y0) < 2:
            raise ValueError("annotation bbox is too small")
        if self.kind not in {"ADD", "ADJUST"}:
            raise ValueError("annotation kind must be ADD or ADJUST")
        if (self.kind == "ADJUST") != (self.adjusts_region_index is not None):
            raise ValueError("only ADJUST annotations name the region they adjust")
        if self.adjusts_region_index is not None and (
            type(self.adjusts_region_index) is not int or self.adjusts_region_index < 0
        ):
            raise ValueError("adjusts_region_index must be a non-negative integer")


class FieldAdjudicationStatus(StrEnum):
    GOLD = "GOLD"
    REVIEWED = "REVIEWED"
    WEAK = "WEAK"
    EXCLUDED = "EXCLUDED"
    CONFLICTED = "CONFLICTED"


@dataclass(frozen=True, slots=True)
class FieldOccurrenceSubmission:
    tenant_id: str
    run_id: UUID
    idempotency_key: str
    request_digest: str
    document_id: str
    field_id: str
    element_type: str
    original_value: Any
    evidence_regions: list[dict[str, Any]]
    provenance: dict[str, Any]


@dataclass(frozen=True, slots=True)
class FieldReviewSubmission:
    tenant_id: str
    occurrence_id: UUID
    idempotency_key: str
    request_digest: str
    action: FieldReviewAction
    corrected_value: Any | None
    reason_code: str
    reviewer_id: str
    decided_at: datetime
    reason_suggestion: str | None = None
    reviewer_note: str | None = None
    annotation: "EvidenceAnnotation | None" = None


@dataclass(frozen=True, slots=True)
class FieldAdjudicationSubmission:
    tenant_id: str
    field_decision_id: UUID
    idempotency_key: str
    request_digest: str
    status: FieldAdjudicationStatus
    adjudicator_id: str
    rationale_code: str
    adjudicated_at: datetime

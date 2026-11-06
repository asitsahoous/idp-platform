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

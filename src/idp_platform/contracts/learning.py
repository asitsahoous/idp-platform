"""Immutable correction and audit evidence captured before the learning plane exists."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from uuid import UUID


class LearningEvidenceKind(StrEnum):
    CORRECTION = "CORRECTION"
    ADJUDICATION = "ADJUDICATION"
    BLIND_AUDIT = "BLIND_AUDIT"


class LabelValueKind(StrEnum):
    SOURCE_TRUTH = "SOURCE_TRUTH"
    BUSINESS_NORMALIZED = "BUSINESS_NORMALIZED"
    REVIEWER_DISPOSITION = "REVIEWER_DISPOSITION"


class LabelReasonCode(StrEnum):
    GEOMETRY = "GEOMETRY"
    OCR = "OCR"
    RECOGNITION = "RECOGNITION"
    SEMANTIC_INTERPRETATION = "SEMANTIC_INTERPRETATION"
    NORMALIZATION = "NORMALIZATION"
    MISSING_VALUE = "MISSING_VALUE"
    UNSUPPORTED_VALUE = "UNSUPPORTED_VALUE"
    SOURCE_DOCUMENT_ERROR = "SOURCE_DOCUMENT_ERROR"
    REVIEWER_PREFERENCE = "REVIEWER_PREFERENCE"


class AdjudicationStatus(StrEnum):
    PENDING = "PENDING"
    GOLD = "GOLD"
    REVIEWED = "REVIEWED"
    WEAK = "WEAK"
    EXCLUDED = "EXCLUDED"
    CONFLICTED = "CONFLICTED"


class ConsentState(StrEnum):
    EVALUATION_AND_CALIBRATION_ONLY = "EVALUATION_AND_CALIBRATION_ONLY"
    TENANT_TRAINING_ALLOWED = "TENANT_TRAINING_ALLOWED"
    PLATFORM_ELEMENT_TRAINING_ALLOWED = "PLATFORM_ELEMENT_TRAINING_ALLOWED"
    REVOKED = "REVOKED"


class CandidateKind(StrEnum):
    """The immutable artifact layer a proposal may address."""

    ELEMENT_SKILL = "ELEMENT_SKILL"
    TYPE_ELEMENT_CELL = "TYPE_ELEMENT_CELL"
    # A proposal to onboard a previously-unseen document type. It carries observed element
    # kinds and salient vocabulary (see runtime.packet_stages.propose_document_type); approval
    # scaffolds a new domain pack (scripts/scaffold_document_type.py) that the harness, cells,
    # and element skills then learn, before any extraction binding is registered.
    DOCUMENT_TYPE = "DOCUMENT_TYPE"


class CandidateStatus(StrEnum):
    """Drafts cannot serve; lifecycle transitions arrive with promotion."""

    DRAFT = "DRAFT"


@dataclass(frozen=True, slots=True)
class LearningEvidenceSubmission:
    """The M1 fixed correction-event record; it is not yet a training label."""

    tenant_id: str
    run_id: UUID
    idempotency_key: str
    request_digest: str
    event_kind: LearningEvidenceKind
    document_id: str
    field_id: str | None
    element_type: str | None
    layout_family: str | None
    source_family: str | None
    original_value: Any
    corrected_value: Any
    value_kind: LabelValueKind
    reason_code: LabelReasonCode
    exception_trigger: str
    source_page: int | None
    evidence_regions: list[dict[str, Any]]
    crop_artifact: dict[str, Any] | None
    reviewer_id: str
    reviewed_at: str
    adjudication_status: AdjudicationStatus
    consent_state: ConsentState
    permission_scope: dict[str, Any]
    provenance: dict[str, Any]


@dataclass(frozen=True, slots=True)
class LearningEvidenceResult:
    evidence_id: UUID
    created: bool


@dataclass(frozen=True, slots=True)
class CandidateSubmission:
    """A reviewable proposal derived from one eligible evidence event."""

    tenant_id: str
    evidence_id: UUID
    idempotency_key: str
    request_digest: str
    candidate_kind: CandidateKind
    element_kind: str
    document_type_id: str | None
    proposal: dict[str, Any]
    provenance: dict[str, Any]


@dataclass(frozen=True, slots=True)
class CandidateResult:
    candidate_id: UUID
    created: bool
    status: CandidateStatus

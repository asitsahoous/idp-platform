"""Durable contracts for a multi-document, sector-neutral packet."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TypedDict
from uuid import UUID


class PacketStatus(StrEnum):
    OPEN = "OPEN"
    INCOMPLETE = "INCOMPLETE"
    READY_FOR_VERIFICATION = "READY_FOR_VERIFICATION"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    COMPLETED = "COMPLETED"


class PacketDocumentStatus(StrEnum):
    RECEIVED = "RECEIVED"
    CLASSIFICATION_EXCEPTION = "CLASSIFICATION_EXCEPTION"
    SEGMENTATION_EXCEPTION = "SEGMENTATION_EXCEPTION"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class PacketComparisonDisposition(StrEnum):
    PASS = "PASS"
    REVIEW_CANDIDATE = "REVIEW_CANDIDATE"
    INPUT_INCOMPLETE = "INPUT_INCOMPLETE"


class PacketManifest(TypedDict, total=False):
    """Pinned policy for required documents and future set-scoped rules."""

    packet_type_id: str
    version: str
    rulebook_id: str
    required_document_types: list[str]
    comparison_rules: list[dict[str, object]]


@dataclass(frozen=True, slots=True)
class PacketSubmission:
    tenant_id: str
    idempotency_key: str
    request_digest: str
    sector_id: str
    packet_type_id: str
    packet_version: str
    manifest_digest: str


@dataclass(frozen=True, slots=True)
class PacketSubmissionResult:
    packet_id: UUID
    status: PacketStatus
    created: bool


class DocumentStage(StrEnum):
    CLASSIFICATION = "CLASSIFICATION"
    SEGMENTATION = "SEGMENTATION"


class StageDisposition(StrEnum):
    KNOWN = "KNOWN"
    UNKNOWN = "UNKNOWN"
    AMBIGUOUS = "AMBIGUOUS"
    FAILED = "FAILED"
    INCOMPLETE = "INCOMPLETE"


@dataclass(frozen=True, slots=True)
class DocumentStageSubmission:
    """Append one observed result; a later result never rewrites its history.

    A packet document represents one logical document. A splitter registers
    each logical document with its original source pages, then records the
    resolved pages here. Classification candidates are evidence, never a type
    selection. Only KNOWN results can contribute to packet readiness.
    """

    tenant_id: str
    packet_id: UUID
    packet_document_id: UUID
    idempotency_key: str
    stage: DocumentStage
    disposition: StageDisposition
    provenance: dict[str, object]
    reason_code: str | None = None
    document_type_id: str | None = None
    candidate_document_types: tuple[str, ...] = ()
    resolved_pages: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class DocumentStageResult:
    stage_record_id: UUID
    created: bool


@dataclass(frozen=True, slots=True)
class PacketDocumentResult:
    packet_document_id: UUID
    created: bool

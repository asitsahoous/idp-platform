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


class PacketManifest(TypedDict):
    """Pinned policy for required documents and future set-scoped rules."""

    packet_type_id: str
    version: str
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

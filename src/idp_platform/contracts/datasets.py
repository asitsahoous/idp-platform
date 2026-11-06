"""Immutable learning labels and dataset snapshot contracts."""
from dataclasses import dataclass
from typing import Any
from uuid import UUID

@dataclass(frozen=True, slots=True)
class LabelSubmission:
    tenant_id: str
    adjudication_id: UUID
    idempotency_key: str
    request_digest: str
    label_schema_version: str

@dataclass(frozen=True, slots=True)
class DatasetSubmission:
    tenant_id: str
    idempotency_key: str
    request_digest: str
    dataset_name: str
    label_ids: tuple[UUID, ...]
    manifest: dict[str, Any]

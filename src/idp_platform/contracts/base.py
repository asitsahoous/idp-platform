"""Sector-neutral identifiers and state vocabulary.

Domain-specific fields and rules belong in versioned type snapshots, not here.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from idp_platform.contracts.domain import ElementContract, RetryPolicy


class ExecutionStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING_REVIEW = "WAITING_REVIEW"
    PARKED = "PARKED"  # Legacy persisted value; do not emit for new review waits.
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED_VERSION_SKEW = "BLOCKED_VERSION_SKEW"


class GovernanceStatus(StrEnum):
    ALLOWED = "ALLOWED"
    BLOCKED = "BLOCKED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    GOVERNED_COMPLETE = "GOVERNED_COMPLETE"
    FAILED_VALIDATION = "FAILED_VALIDATION"


class AcceptanceState(StrEnum):
    AUTO_ACCEPTED = "AUTO_ACCEPTED"
    PENDING_REVIEW = "PENDING_REVIEW"
    ACCEPTED_AFTER_REVIEW = "ACCEPTED_AFTER_REVIEW"
    EXCEPTIONED = "EXCEPTIONED"
    REJECTED = "REJECTED"
    NOT_EVALUATED = "NOT_EVALUATED"


@dataclass(frozen=True, slots=True)
class ArtifactRef:
    """Immutable pointer to an artifact outside graph state."""

    artifact_id: str
    sha256: str
    media_type: str
    byte_length: int


@dataclass(frozen=True, slots=True)
class TypeSnapshotRef:
    """Pinned, immutable type contract selected for one execution."""

    sector_id: str
    document_type_id: str
    version: str
    digest: str


@dataclass(frozen=True, slots=True)
class ElementSkillSnapshotRef:
    """Pinned platform capability mechanics used for one element kind.

    This snapshot may describe generic layout or perception behavior only.  It
    cannot carry a document type's field semantics or business rules.
    """

    element_kind: str
    version: str
    digest: str


@dataclass(frozen=True, slots=True)
class ElementCellSnapshotRef:
    """Pinned type-by-element guidance; a bridge, not a second type skill."""

    element_kind: str
    version: str
    digest: str


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    """Version pins that must remain stable across a resumable execution."""

    context_id: str
    graph_version: str
    graph_artifact_digest: str
    langgraph_version: str
    state_schema_version: str
    type_snapshot: TypeSnapshotRef
    rules_version: str
    model_registry_version: str
    prompt_builder_version: str
    retry_policy: RetryPolicy
    element_contract: ElementContract
    routing_profile: dict[str, Any] | None = None
    element_skill_snapshots: tuple[ElementSkillSnapshotRef, ...] = ()
    element_cell_snapshots: tuple[ElementCellSnapshotRef, ...] = ()
    prompt_set_sha256: str = ""
    hint_set_sha256: str = ""


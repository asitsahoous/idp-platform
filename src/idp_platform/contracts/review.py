"""Minimal durable review decision contract used by the M1 review gate."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from uuid import UUID


class ReviewAction(StrEnum):
    ACCEPT_EXCEPTIONS = "ACCEPT_EXCEPTIONS"
    REJECT_PACKAGE = "REJECT_PACKAGE"


@dataclass(frozen=True, slots=True)
class ReviewDecisionSubmission:
    tenant_id: str
    run_id: UUID
    decision_id: UUID
    request_digest: str
    action: ReviewAction
    reviewer_id: str
    decided_at: str
    rationale_code: str | None

    def payload(self) -> dict[str, Any]:
        return {
            "decision_id": str(self.decision_id),
            "action": self.action.value,
            "reviewer_id": self.reviewer_id,
            "decided_at": self.decided_at,
            "rationale_code": self.rationale_code,
        }


@dataclass(frozen=True, slots=True)
class ReviewDecisionResult:
    review_case_id: UUID
    decision_id: UUID
    created: bool

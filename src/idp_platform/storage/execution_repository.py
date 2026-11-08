"""Atomic package registration, event history, and outbox operations."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.contracts.learning import (
    CandidateKind,
    CandidateResult,
    CandidateStatus,
    CandidateSubmission,
    LearningEvidenceResult,
    LearningEvidenceSubmission,
)
from idp_platform.contracts.review import (
    ReviewDecisionResult,
    ReviewDecisionSubmission,
)


@dataclass(frozen=True, slots=True)
class PackageSubmission:
    tenant_id: str
    idempotency_key: str
    request_digest: str
    source_artifact: dict[str, Any]
    sector_id: str
    document_type_id: str
    type_version: str
    type_digest: str
    execution_context: dict[str, Any]
    graph_version: str = "m0"
    state_schema_version: str = "1"


@dataclass(frozen=True, slots=True)
class SubmissionResult:
    run_id: UUID
    status: str
    created: bool


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for a different request."""


class PackageNotFound(LookupError):
    """The tenant has no access to the requested package."""


class CandidateIneligible(ValueError):
    """Stored evidence cannot safely support a learning candidate."""


class ReviewCaseUnavailable(ValueError):
    """A review case is unavailable for a new decision."""


@dataclass(frozen=True, slots=True)
class AttemptReservation:
    attempt_id: UUID
    completed_result: dict[str, Any] | None


class ExecutionRepository:
    def __init__(self, pool: ConnectionPool, *, ledger: Any | None = None):
        self.pool = pool
        self.ledger = ledger

    def submit_package(self, submission: PackageSubmission) -> SubmissionResult:
        new_run_id = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            inserted = conn.execute(
                """
                INSERT INTO package_runs (
                    run_id, tenant_id, idempotency_key, request_digest, source_artifact,
                    sector_id, document_type_id, type_version, type_digest,
                    execution_context, graph_version, state_schema_version, status
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING')
                ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
                RETURNING run_id, status
                """,
                (
                    new_run_id,
                    submission.tenant_id,
                    submission.idempotency_key,
                    submission.request_digest,
                    Jsonb(submission.source_artifact),
                    submission.sector_id,
                    submission.document_type_id,
                    submission.type_version,
                    submission.type_digest,
                    Jsonb(submission.execution_context),
                    submission.graph_version,
                    submission.state_schema_version,
                ),
            ).fetchone()
            if inserted:
                run_id = inserted["run_id"]
                conn.execute(
                    "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                    (run_id, "PACKAGE_REGISTERED", Jsonb({"status": "PENDING"})),
                )
                conn.execute(
                    """
                    INSERT INTO outbox_events(aggregate_type,aggregate_id,event_type,payload)
                    VALUES ('package_run',%s,'PACKAGE_SUBMITTED',%s)
                    """,
                    (run_id, Jsonb({"run_id": str(run_id)})),
                )
                return SubmissionResult(run_id, inserted["status"], True)

            existing = conn.execute(
                """
                SELECT run_id, request_digest, status FROM package_runs
                WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE
                """,
                (submission.tenant_id, submission.idempotency_key),
            ).fetchone()
            if existing["request_digest"] != submission.request_digest:
                raise IdempotencyConflict(
                    "Idempotency key was already used with a different request payload"
                )
            return SubmissionResult(existing["run_id"], existing["status"], False)

    def get_package(self, tenant_id: str, run_id: UUID) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT * FROM package_runs WHERE tenant_id=%s AND run_id=%s",
                (tenant_id, run_id),
            ).fetchone()

    def get_package_by_id(self, run_id: UUID) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute("SELECT * FROM package_runs WHERE run_id=%s", (run_id,)).fetchone()

    def capture_learning_evidence(
        self, submission: LearningEvidenceSubmission
    ) -> LearningEvidenceResult:
        """Persist the fixed M1 evidence record and link it to the run audit history.

        This is capture only. It neither creates a learning label nor makes any
        candidate, calibration, retrieval, or model-training decision.
        """
        evidence_id = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            package = conn.execute(
                "SELECT run_id FROM package_runs WHERE tenant_id=%s AND run_id=%s FOR UPDATE",
                (submission.tenant_id, submission.run_id),
            ).fetchone()
            if package is None:
                raise PackageNotFound("Package not found")
            inserted = conn.execute(
                """
                INSERT INTO learning_evidence_events(
                    evidence_id, tenant_id, run_id, idempotency_key, request_digest,
                    event_kind, document_id, field_id, element_type, layout_family,
                    source_family, original_value, corrected_value, value_kind,
                    reason_code, exception_trigger, source_page, evidence_regions,
                    crop_artifact, reviewer_id, reviewed_at, adjudication_status,
                    consent_state, permission_scope, provenance
                ) VALUES (
                    %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                    %s::timestamptz,%s,%s,%s,%s
                ) ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
                RETURNING evidence_id
                """,
                (
                    evidence_id,
                    submission.tenant_id,
                    submission.run_id,
                    submission.idempotency_key,
                    submission.request_digest,
                    submission.event_kind.value,
                    submission.document_id,
                    submission.field_id,
                    submission.element_type,
                    submission.layout_family,
                    submission.source_family,
                    Jsonb(submission.original_value),
                    Jsonb(submission.corrected_value),
                    submission.value_kind.value,
                    submission.reason_code.value,
                    submission.exception_trigger,
                    submission.source_page,
                    Jsonb(submission.evidence_regions),
                    Jsonb(submission.crop_artifact) if submission.crop_artifact else None,
                    submission.reviewer_id,
                    submission.reviewed_at,
                    submission.adjudication_status.value,
                    submission.consent_state.value,
                    Jsonb(submission.permission_scope),
                    Jsonb(submission.provenance),
                ),
            ).fetchone()
            if inserted is None:
                existing = conn.execute(
                    "SELECT evidence_id, request_digest FROM learning_evidence_events "
                    "WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE",
                    (submission.tenant_id, submission.idempotency_key),
                ).fetchone()
                if existing["request_digest"] != submission.request_digest:
                    raise IdempotencyConflict(
                        "Idempotency key was already used with different learning evidence"
                    )
                return LearningEvidenceResult(existing["evidence_id"], False)

            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (
                    submission.run_id,
                    "LEARNING_EVIDENCE_CAPTURED",
                    Jsonb(
                        {
                            "evidence_id": str(evidence_id),
                            "event_kind": submission.event_kind.value,
                            "adjudication_status": submission.adjudication_status.value,
                            "consent_state": submission.consent_state.value,
                        }
                    ),
                ),
            )
            return LearningEvidenceResult(evidence_id, True)

    def create_learning_candidate(self, submission: CandidateSubmission) -> CandidateResult:
        """Create an immutable non-serving draft from eligible stored evidence."""
        candidate_id = uuid4()
        proposal_sha256 = hashlib.sha256(json.dumps(
            submission.proposal, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")).hexdigest()
        with self.pool.connection() as conn, conn.transaction():
            evidence = conn.execute(
                "SELECT e.evidence_id,e.run_id,e.event_kind,e.adjudication_status,e.consent_state,"
                "e.permission_scope,e.element_type,p.document_type_id "
                "FROM learning_evidence_events e JOIN package_runs p "
                "ON p.run_id=e.run_id AND p.tenant_id=e.tenant_id "
                "WHERE e.tenant_id=%s AND e.evidence_id=%s FOR UPDATE OF e,p",
                (submission.tenant_id, submission.evidence_id),
            ).fetchone()
            if evidence is None:
                raise PackageNotFound("Learning evidence not found")
            if evidence["event_kind"] not in {"CORRECTION", "ADJUDICATION"}:
                raise CandidateIneligible("Only correction or adjudication evidence can create a candidate")
            if evidence["adjudication_status"] != "GOLD":
                raise CandidateIneligible("Candidate evidence must have GOLD adjudication")
            if not isinstance(evidence["permission_scope"], dict) or evidence["permission_scope"].get("candidate_generation") is not True:
                raise CandidateIneligible("Evidence does not grant candidate_generation permission")
            if evidence["element_type"] != submission.element_kind:
                raise CandidateIneligible("Candidate element kind does not match evidence")
            consent = evidence["consent_state"]
            if submission.candidate_kind is CandidateKind.ELEMENT_SKILL:
                if submission.document_type_id is not None:
                    raise CandidateIneligible("Element candidates must not name a document type")
                if consent != "PLATFORM_ELEMENT_TRAINING_ALLOWED":
                    raise CandidateIneligible("Element candidates require platform-element training consent")
            elif submission.candidate_kind is CandidateKind.TYPE_ELEMENT_CELL:
                if submission.document_type_id != evidence["document_type_id"]:
                    raise CandidateIneligible("Cell candidate document type does not match source evidence")
                if consent not in {"TENANT_TRAINING_ALLOWED", "PLATFORM_ELEMENT_TRAINING_ALLOWED"}:
                    raise CandidateIneligible("Cell candidates require training consent")
            elif submission.candidate_kind is CandidateKind.DOCUMENT_TYPE:
                if submission.document_type_id is None:
                    raise CandidateIneligible("DOCUMENT_TYPE candidates require a proposed document_type_id")
                if consent not in {"TENANT_TRAINING_ALLOWED", "PLATFORM_ELEMENT_TRAINING_ALLOWED"}:
                    raise CandidateIneligible("DOCUMENT_TYPE candidates require training consent")
            else:
                raise CandidateIneligible(f"Unsupported candidate kind: {submission.candidate_kind.value}")
            provenance = dict(submission.provenance)
            provenance["verified_source_document_type_id"] = evidence["document_type_id"]
            inserted = conn.execute(
                "INSERT INTO learning_candidate_snapshots(candidate_id,tenant_id,evidence_id,"
                "idempotency_key,request_digest,candidate_kind,element_kind,document_type_id,"
                "proposal,proposal_sha256,provenance) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING candidate_id",
                (candidate_id, submission.tenant_id, submission.evidence_id,
                 submission.idempotency_key, submission.request_digest,
                 submission.candidate_kind.value, submission.element_kind,
                 submission.document_type_id, Jsonb(submission.proposal), proposal_sha256,
                 Jsonb(provenance)),
            ).fetchone()
            if inserted is None:
                existing = conn.execute(
                    "SELECT candidate_id,request_digest,status FROM learning_candidate_snapshots "
                    "WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE",
                    (submission.tenant_id, submission.idempotency_key),
                ).fetchone()
                if existing["request_digest"] != submission.request_digest:
                    raise IdempotencyConflict("Idempotency key was already used with different candidate content")
                return CandidateResult(existing["candidate_id"], False, CandidateStatus(existing["status"]))
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (evidence["run_id"], "LEARNING_CANDIDATE_DRAFTED", Jsonb({
                    "candidate_id": str(candidate_id), "evidence_id": str(submission.evidence_id),
                    "candidate_kind": submission.candidate_kind.value,
                    "verified_source_document_type_id": evidence["document_type_id"],
                    "proposal_sha256": proposal_sha256, "status": CandidateStatus.DRAFT.value,
                })),
            )
            if self.ledger is not None:
                self.ledger.record(
                    submission.tenant_id,
                    entry_kind="LEARNING_CANDIDATE_DRAFTED",
                    aggregate_type="learning_candidate",
                    aggregate_id=candidate_id,
                    summary={
                        "candidate_kind": submission.candidate_kind.value,
                        "evidence_id": str(submission.evidence_id),
                        "document_type_id": submission.document_type_id,
                        "proposal_sha256": proposal_sha256,
                    },
                )
            return CandidateResult(candidate_id, True, CandidateStatus.DRAFT)

    def list_learning_candidates(self, tenant_id: str) -> list[dict[str, Any]]:
        """Read immutable metadata only; no runtime mutation route exists."""
        with self.pool.connection() as conn:
            return list(conn.execute(
                "SELECT candidate_id,evidence_id,candidate_kind,element_kind,document_type_id,"
                "proposal,proposal_sha256,provenance,status,created_at "
                "FROM learning_candidate_snapshots WHERE tenant_id=%s ORDER BY created_at,candidate_id",
                (tenant_id,),
            ).fetchall())

    def list_events(self, tenant_id: str, run_id: UUID) -> list[dict[str, Any]] | None:
        with self.pool.connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM package_runs WHERE tenant_id=%s AND run_id=%s",
                (tenant_id, run_id),
            ).fetchone()
            if not exists:
                return None
            return conn.execute(
                "SELECT event_id,event_type,event_version,occurred_at,payload "
                "FROM execution_events WHERE run_id=%s ORDER BY event_id",
                (run_id,),
            ).fetchall()

    def prepare_review_case(
        self,
        run_id: UUID,
        token: UUID,
        generation: int,
        exception_fields: list[str],
        hint_context: dict[str, Any] | None = None,
    ) -> UUID:
        """Persist the review side effect before the graph's pure interrupt node.

        The stable identifier and unique run constraint make an interrupted node
        replay safe. The fencing check rejects an old worker before it can create
        or alter a review case.
        """
        case_id = uuid5(NAMESPACE_URL, f"idp://package/{run_id}/review/v1")
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > now() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if lease is None:
                raise ReviewCaseUnavailable("Worker lost its execution lease")
            package = conn.execute(
                "SELECT tenant_id FROM package_runs WHERE run_id=%s FOR UPDATE", (run_id,)
            ).fetchone()
            if package is None:
                raise PackageNotFound("Package not found")
            existing = conn.execute(
                "SELECT review_case_id FROM review_cases WHERE run_id=%s FOR UPDATE", (run_id,)
            ).fetchone()
            if existing:
                return existing["review_case_id"]
            extra = {key: value for key, value in (hint_context or {}).items() if value is not None}
            conn.execute(
                """
                INSERT INTO review_cases(review_case_id,run_id,tenant_id,status,exception_index)
                VALUES (%s,%s,%s,'OPEN',%s)
                """,
                (case_id, run_id, package["tenant_id"], Jsonb({"fields": exception_fields, **extra})),
            )
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (
                    run_id,
                    "REVIEW_CASE_PREPARED",
                    Jsonb({"review_case_id": str(case_id), "exception_fields": exception_fields, **extra}),
                ),
            )
            return case_id

    def mark_execution_parked(self, run_id: UUID, token: UUID, generation: int) -> bool:
        """Publish WAITING_REVIEW only after LangGraph durably returns an interrupt."""
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > now() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if lease is None:
                return False
            review_case = conn.execute(
                "SELECT 1 FROM review_cases WHERE run_id=%s AND status IN ('OPEN','DECIDED') FOR UPDATE",
                (run_id,),
            ).fetchone()
            if review_case is None:
                return False
            conn.execute(
                "UPDATE package_runs SET status='WAITING_REVIEW',current_node='review_gate',"
                "updated_at=now() WHERE run_id=%s",
                (run_id,),
            )
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (run_id, "EXECUTION_PARKED", Jsonb({"reason": "WAITING_REVIEW"})),
            )
            return True

    def record_review_decision(
        self, submission: ReviewDecisionSubmission
    ) -> ReviewDecisionResult:
        """Record an idempotent decision and enqueue, but do not resume inline."""
        with self.pool.connection() as conn, conn.transaction():
            case = conn.execute(
                """
                SELECT rc.review_case_id,rc.status FROM review_cases rc
                JOIN package_runs pr ON pr.run_id=rc.run_id
                WHERE rc.run_id=%s AND pr.tenant_id=%s FOR UPDATE
                """,
                (submission.run_id, submission.tenant_id),
            ).fetchone()
            if case is None:
                raise PackageNotFound("Review case not found")
            existing = conn.execute(
                "SELECT decision_id,request_digest FROM review_decisions WHERE decision_id=%s FOR UPDATE",
                (submission.decision_id,),
            ).fetchone()
            if existing:
                if existing["request_digest"] != submission.request_digest:
                    raise IdempotencyConflict("Decision ID was already used with different content")
                return ReviewDecisionResult(case["review_case_id"], existing["decision_id"], False)
            if case["status"] != "OPEN":
                raise ReviewCaseUnavailable("Review case is no longer open")
            conn.execute(
                """
                INSERT INTO review_decisions(
                    decision_id,review_case_id,run_id,tenant_id,request_digest,decision,reviewer_id,decided_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s::timestamptz)
                """,
                (
                    submission.decision_id,
                    case["review_case_id"],
                    submission.run_id,
                    submission.tenant_id,
                    submission.request_digest,
                    Jsonb(submission.payload()),
                    submission.reviewer_id,
                    submission.decided_at,
                ),
            )
            conn.execute(
                "UPDATE review_cases SET status='DECIDED',updated_at=now() WHERE review_case_id=%s",
                (case["review_case_id"],),
            )
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (
                    submission.run_id,
                    "REVIEW_DECISION_RECORDED",
                    Jsonb({"decision_id": str(submission.decision_id), "action": submission.action.value}),
                ),
            )
            conn.execute(
                """
                INSERT INTO outbox_events(aggregate_type,aggregate_id,event_type,payload)
                VALUES ('package_run',%s,'PACKAGE_RESUME_REQUESTED',%s)
                """,
                (
                    submission.run_id,
                    Jsonb({"run_id": str(submission.run_id), "decision_id": str(submission.decision_id)}),
                ),
            )
            return ReviewDecisionResult(case["review_case_id"], submission.decision_id, True)

    def load_review_decision(self, run_id: UUID, decision_id: UUID) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(
                """
                SELECT rd.decision,rd.decision_id,rd.review_case_id
                FROM review_decisions rd JOIN review_cases rc ON rc.review_case_id=rd.review_case_id
                WHERE rd.run_id=%s AND rd.decision_id=%s AND rc.status='DECIDED'
                """,
                (run_id, decision_id),
            ).fetchone()

    def mark_review_applied(
        self, run_id: UUID, decision_id: UUID, token: UUID, generation: int
    ) -> bool:
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > now() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if lease is None:
                return False
            case = conn.execute(
                """
                SELECT review_case_id FROM review_cases
                WHERE run_id=%s AND status='DECIDED' FOR UPDATE
                """,
                (run_id,),
            ).fetchone()
            if case is None:
                return False
            conn.execute(
                "UPDATE review_cases SET status='APPLIED',updated_at=now() WHERE review_case_id=%s",
                (case["review_case_id"],),
            )
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (run_id, "REVIEW_DECISION_APPLIED", Jsonb({"decision_id": str(decision_id)})),
            )
            return True

    def complete_execution(
        self,
        run_id: UUID,
        token: UUID,
        generation: int,
        payload: dict[str, Any],
        review_decision_id: UUID | None = None,
    ) -> bool:
        """Atomically close the package and, when present, apply its review decision."""
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > now() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if lease is None:
                return False
            if review_decision_id is not None:
                case = conn.execute(
                    """
                    SELECT rc.review_case_id FROM review_cases rc
                    JOIN review_decisions rd ON rd.review_case_id=rc.review_case_id
                    WHERE rc.run_id=%s AND rc.status='DECIDED' AND rd.decision_id=%s
                    FOR UPDATE
                    """,
                    (run_id, review_decision_id),
                ).fetchone()
                if case is None:
                    return False
                conn.execute(
                    "UPDATE review_cases SET status='APPLIED',updated_at=now() WHERE review_case_id=%s",
                    (case["review_case_id"],),
                )
                conn.execute(
                    "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                    (run_id, "REVIEW_DECISION_APPLIED", Jsonb({"decision_id": str(review_decision_id)})),
                )
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (run_id, "EXECUTION_COMPLETED", Jsonb(payload)),
            )
            conn.execute(
                "UPDATE package_runs SET status='COMPLETED',current_node='END',updated_at=now() "
                "WHERE run_id=%s",
                (run_id,),
            )
            return True

    def claim_next_outbox(self, owner_id: str, lease_seconds: int = 30) -> dict[str, Any] | None:
        """Atomically claim one event; callers must be idempotent across redelivery."""
        claim_token = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            event = conn.execute(
                """
                SELECT event_id,aggregate_id,event_type,payload
                FROM outbox_events
                WHERE published_at IS NULL AND (claimed_until IS NULL OR claimed_until < now())
                ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
                """
            ).fetchone()
            if not event:
                return None
            claimed = conn.execute(
                "UPDATE outbox_events SET claimed_until=now() + (%s * interval '1 second'), "
                "claimed_by=%s,claim_token=%s,attempts=attempts+1 WHERE event_id=%s "
                "RETURNING event_id,aggregate_id,event_type,payload,claimed_by,claim_token",
                (lease_seconds, owner_id, claim_token, event["event_id"]),
            ).fetchone()
            return claimed

    def acquire_execution_lease(
        self, run_id: UUID, owner_id: str, lease_seconds: int = 60
    ) -> dict[str, Any] | None:
        token = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            row = conn.execute(
                """
                INSERT INTO execution_leases(run_id,owner_id,fencing_token,generation,expires_at)
                VALUES (%s,%s,%s,%s,now() + (%s * interval '1 second'))
                ON CONFLICT(run_id) DO UPDATE SET owner_id=EXCLUDED.owner_id,
                    fencing_token=EXCLUDED.fencing_token,
                    generation=execution_leases.generation + 1,
                    expires_at=EXCLUDED.expires_at,heartbeat_at=now()
                WHERE execution_leases.expires_at <= now()
                RETURNING run_id,owner_id,fencing_token,generation,expires_at
                """,
                (run_id, owner_id, token, 1, lease_seconds),
            ).fetchone()
            return row

    def event_exists(self, run_id: UUID, event_type: str) -> bool:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT 1 FROM execution_events WHERE run_id=%s AND event_type=%s LIMIT 1", (run_id, event_type)
            ).fetchone() is not None

    def latest_event_payload(self, run_id: UUID, event_type: str) -> dict[str, Any] | None:
        """Most recent payload for an event type on a run (append-only log order)."""
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT payload FROM execution_events WHERE run_id=%s AND event_type=%s "
                "ORDER BY event_id DESC LIMIT 1",
                (run_id, event_type),
            ).fetchone()
        if row is None:
            return None
        payload = row["payload"]
        return dict(payload) if isinstance(payload, dict) else None

    def append_fenced_event(
        self, run_id: UUID, token: UUID, generation: int, event_type: str,
        payload: dict[str, Any], status: str | None = None, current_node: str | None = None,
    ) -> bool:
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > now() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if not lease:
                return False
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (run_id, event_type, Jsonb(payload)),
            )
            if status is not None:
                conn.execute(
                    "UPDATE package_runs SET status=%s,current_node=%s,updated_at=now() WHERE run_id=%s",
                    (status, current_node, run_id),
                )
            return True

    def reserve_execution_attempt(self, run_id: UUID, token: UUID, generation: int,
                                  operation_key: str, request_digest: str) -> AttemptReservation:
        """Reserve a deterministic graph operation or return its persisted update."""
        attempt_id = uuid5(NAMESPACE_URL, f"idp://package/{run_id}/attempt/{operation_key}")
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > clock_timestamp() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if lease is None:
                raise ReviewCaseUnavailable("Worker lost its execution lease")
            current = conn.execute(
                "SELECT attempt_id,request_digest,status,result FROM execution_attempts "
                "WHERE run_id=%s AND operation_key=%s FOR UPDATE", (run_id, operation_key)
            ).fetchone()
            if current is None:
                conn.execute(
                    "INSERT INTO execution_attempts(attempt_id,run_id,operation_key,request_digest,status,owner_token,owner_generation) "
                    "VALUES (%s,%s,%s,%s,'RESERVED',%s,%s)",
                    (attempt_id, run_id, operation_key, request_digest, token, generation),
                )
                return AttemptReservation(attempt_id, None)
            if current["request_digest"] != request_digest:
                raise IdempotencyConflict("Attempt operation key was reused with different input")
            if current["status"] == "COMPLETED":
                return AttemptReservation(current["attempt_id"], current["result"])
            conn.execute(
                "UPDATE execution_attempts SET owner_token=%s,owner_generation=%s,updated_at=now() WHERE attempt_id=%s",
                (token, generation, current["attempt_id"]),
            )
            return AttemptReservation(current["attempt_id"], None)

    def complete_execution_attempt(self, run_id: UUID, token: UUID, generation: int,
                                   attempt_id: UUID, request_digest: str, result: dict[str, Any]) -> dict[str, Any]:
        """Store one node update and its audit event under the current lease fence."""
        with self.pool.connection() as conn, conn.transaction():
            lease = conn.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > clock_timestamp() FOR UPDATE",
                (run_id, token, generation),
            ).fetchone()
            if lease is None:
                raise ReviewCaseUnavailable("Worker lost its execution lease")
            attempt = conn.execute(
                "SELECT operation_key,request_digest,status,owner_token,owner_generation,result "
                "FROM execution_attempts WHERE attempt_id=%s AND run_id=%s FOR UPDATE", (attempt_id, run_id)
            ).fetchone()
            if attempt is None or attempt["request_digest"] != request_digest:
                raise IdempotencyConflict("Attempt completion does not match its reservation")
            if attempt["status"] == "COMPLETED":
                if attempt["result"] != result:
                    raise IdempotencyConflict("Attempt was already completed with a different result")
                return attempt["result"]
            if attempt["owner_token"] != token or attempt["owner_generation"] != generation:
                raise ReviewCaseUnavailable("Attempt reservation belongs to a newer worker")
            conn.execute(
                "UPDATE execution_attempts SET status='COMPLETED',result=%s,completed_at=now(),updated_at=now() WHERE attempt_id=%s",
                (Jsonb(result), attempt_id),
            )
            conn.execute(
                "INSERT INTO execution_events(run_id,event_type,payload) VALUES (%s,%s,%s)",
                (run_id, "EXECUTION_ATTEMPT_COMPLETED", Jsonb({"attempt_id": str(attempt_id), "operation_key": attempt["operation_key"]})),
            )
            return result

    def release_execution_lease(self, run_id: UUID, token: UUID, generation: int) -> bool:
        """Release a parked run so a later resume worker may acquire it."""
        with self.pool.connection() as conn, conn.transaction():
            cursor = conn.execute(
                "UPDATE execution_leases SET expires_at=now(),heartbeat_at=now() "
                "WHERE run_id=%s AND fencing_token=%s AND generation=%s",
                (run_id, token, generation),
            )
            return cursor.rowcount == 1

    def renew_execution_lease(
        self, run_id: UUID, token: UUID, generation: int, lease_seconds: int
    ) -> bool:
        """Extend only a still-current lease; an expired worker cannot revive itself."""
        with self.pool.connection() as conn, conn.transaction():
            cursor = conn.execute(
                "UPDATE execution_leases SET expires_at=now() + (%s * interval '1 second'), "
                "heartbeat_at=now() WHERE run_id=%s AND fencing_token=%s AND generation=%s "
                "AND expires_at > now()",
                (lease_seconds, run_id, token, generation),
            )
            return cursor.rowcount == 1

    def renew_outbox_claim(self, event_id: UUID, claim_token: UUID, lease_seconds: int) -> bool:
        """Extend only the worker's live outbox claim."""
        with self.pool.connection() as conn:
            cursor = conn.execute(
                "UPDATE outbox_events SET claimed_until=now() + (%s * interval '1 second') "
                "WHERE event_id=%s AND claim_token=%s AND published_at IS NULL "
                "AND claimed_until > now()",
                (lease_seconds, event_id, claim_token),
            )
            return cursor.rowcount == 1

    def mark_outbox_published(self, event_id: UUID, claim_token: UUID) -> bool:
        with self.pool.connection() as conn:
            cursor = conn.execute(
                "UPDATE outbox_events SET published_at=now(),claimed_until=NULL "
                "WHERE event_id=%s AND claim_token=%s AND published_at IS NULL",
                (event_id, claim_token),
            )
            return cursor.rowcount == 1

    def release_outbox_claim(self, event_id: UUID, claim_token: UUID) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                "UPDATE outbox_events SET claimed_until=NULL,claimed_by=NULL,claim_token=NULL "
                "WHERE event_id=%s AND claim_token=%s AND published_at IS NULL",
                (event_id, claim_token),
            )

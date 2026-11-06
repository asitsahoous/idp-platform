"""Persistence for append-only occurrence review and adjudication."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.contracts.field_review import (
    FieldAdjudicationSubmission, FieldOccurrenceSubmission, FieldReviewSubmission,
)
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound


@dataclass(frozen=True, slots=True)
class FieldRecordResult:
    record_id: UUID
    created: bool


class FieldReviewRepository:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    @staticmethod
    def _replay_or_conflict(conn: Any, table: str, tenant: str, key: str, digest: str, id_column: str) -> FieldRecordResult:
        existing = conn.execute(
            f"SELECT {id_column},request_digest FROM {table} WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE",
            (tenant, key),
        ).fetchone()
        if existing["request_digest"] != digest:
            raise IdempotencyConflict("Idempotency key was already used with different field-review content")
        return FieldRecordResult(existing[id_column], False)

    def register_occurrence(self, submission: FieldOccurrenceSubmission) -> FieldRecordResult:
        occurrence_id = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            if conn.execute("SELECT 1 FROM package_runs WHERE tenant_id=%s AND run_id=%s FOR UPDATE", (submission.tenant_id, submission.run_id)).fetchone() is None:
                raise PackageNotFound("Package not found")
            row = conn.execute(
                """INSERT INTO field_occurrences(occurrence_id,tenant_id,run_id,idempotency_key,request_digest,document_id,field_id,element_type,original_value,evidence_regions,provenance)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING occurrence_id""",
                (occurrence_id, submission.tenant_id, submission.run_id, submission.idempotency_key, submission.request_digest,
                 submission.document_id, submission.field_id, submission.element_type, Jsonb(submission.original_value),
                 Jsonb(submission.evidence_regions), Jsonb(submission.provenance)),
            ).fetchone()
            if row is None:
                return self._replay_or_conflict(conn, "field_occurrences", submission.tenant_id, submission.idempotency_key, submission.request_digest, "occurrence_id")
            return FieldRecordResult(occurrence_id, True)

    def record_decision(self, submission: FieldReviewSubmission) -> FieldRecordResult:
        decision_id = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            occurrence = conn.execute(
                "SELECT o.occurrence_id,p.source_artifact FROM field_occurrences o "
                "JOIN package_runs p ON p.run_id=o.run_id AND p.tenant_id=o.tenant_id "
                "WHERE o.tenant_id=%s AND o.occurrence_id=%s FOR UPDATE OF o",
                (submission.tenant_id, submission.occurrence_id),
            ).fetchone()
            if occurrence is None:
                raise PackageNotFound("Field occurrence not found")
            row = conn.execute(
                """INSERT INTO field_review_decisions(field_decision_id,occurrence_id,tenant_id,idempotency_key,request_digest,action,corrected_value,reason_code,reviewer_id,decided_at,reason_suggestion,reviewer_note)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING field_decision_id""",
                (decision_id, submission.occurrence_id, submission.tenant_id, submission.idempotency_key, submission.request_digest,
                 submission.action.value, Jsonb(submission.corrected_value) if submission.corrected_value is not None else None,
                 submission.reason_code, submission.reviewer_id, submission.decided_at,
                 submission.reason_suggestion, submission.reviewer_note),
            ).fetchone()
            if row is None:
                return self._replay_or_conflict(conn, "field_review_decisions", submission.tenant_id, submission.idempotency_key, submission.request_digest, "field_decision_id")
            if submission.annotation is not None:
                annotation = submission.annotation
                # The artifact identity comes from the run's pinned source, never from the caller.
                source = occurrence["source_artifact"]
                conn.execute(
                    """INSERT INTO field_evidence_annotations(annotation_id,tenant_id,occurrence_id,field_decision_id,
                       source_artifact_id,source_sha256,page,coordinate_space,page_width,page_height,bbox,kind,
                       adjusts_region_index,reviewer_id,annotated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,'image_pixels',%s,%s,%s,%s,%s,%s,%s)""",
                    (uuid4(), submission.tenant_id, submission.occurrence_id, decision_id, source["artifact_id"],
                     source["sha256"], annotation.page, annotation.page_width, annotation.page_height,
                     Jsonb(list(annotation.bbox)), annotation.kind, annotation.adjusts_region_index,
                     submission.reviewer_id, submission.decided_at),
                )
            return FieldRecordResult(decision_id, True)

    def adjudicate(self, submission: FieldAdjudicationSubmission) -> FieldRecordResult:
        adjudication_id = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            if conn.execute("SELECT 1 FROM field_review_decisions WHERE tenant_id=%s AND field_decision_id=%s FOR UPDATE", (submission.tenant_id, submission.field_decision_id)).fetchone() is None:
                raise PackageNotFound("Field review decision not found")
            row = conn.execute(
                """INSERT INTO field_adjudications(adjudication_id,field_decision_id,tenant_id,idempotency_key,request_digest,status,adjudicator_id,rationale_code,adjudicated_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING adjudication_id""",
                (adjudication_id, submission.field_decision_id, submission.tenant_id, submission.idempotency_key,
                 submission.request_digest, submission.status.value, submission.adjudicator_id, submission.rationale_code,
                 submission.adjudicated_at),
            ).fetchone()
            if row is None:
                return self._replay_or_conflict(conn, "field_adjudications", submission.tenant_id, submission.idempotency_key, submission.request_digest, "adjudication_id")
            return FieldRecordResult(adjudication_id, True)

    def list_occurrences(self, tenant_id: str, run_id: UUID) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return conn.execute(
                """SELECT o.*,
                     COALESCE((SELECT json_agg(d ORDER BY d.created_at) FROM field_review_decisions d
                               WHERE d.occurrence_id=o.occurrence_id AND d.tenant_id=o.tenant_id), '[]') AS decisions,
                     COALESCE((SELECT json_agg(a ORDER BY a.created_at) FROM field_evidence_annotations a
                               WHERE a.occurrence_id=o.occurrence_id AND a.tenant_id=o.tenant_id), '[]') AS annotations
                   FROM field_occurrences o
                   WHERE o.tenant_id=%s AND o.run_id=%s ORDER BY o.created_at""",
                (tenant_id, run_id),
            ).fetchall()

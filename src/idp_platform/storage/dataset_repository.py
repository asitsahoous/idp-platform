"""Append-only label and dataset registry; neither has a serving path."""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from idp_platform.contracts.datasets import DatasetSubmission, LabelSubmission
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound

@dataclass(frozen=True, slots=True)
class RegistryResult:
    record_id: UUID
    created: bool

class DatasetRepository:
    def __init__(self, pool: ConnectionPool): self.pool = pool

    def create_label(self, submission: LabelSubmission) -> RegistryResult:
        label_id = uuid4()
        with self.pool.connection() as c, c.transaction():
            row = c.execute("""SELECT a.adjudication_id,a.status,d.action,d.corrected_value,o.occurrence_id,o.run_id,o.field_id,o.element_type,o.evidence_regions
                FROM field_adjudications a JOIN field_review_decisions d ON d.field_decision_id=a.field_decision_id
                JOIN field_occurrences o ON o.occurrence_id=d.occurrence_id
                WHERE a.tenant_id=%s AND a.adjudication_id=%s FOR UPDATE OF a,d,o""", (submission.tenant_id, submission.adjudication_id)).fetchone()
            if row is None: raise PackageNotFound("Adjudicated field decision not found")
            if row["status"] not in {"GOLD", "REVIEWED"} or row["action"] != "CORRECT":
                raise ValueError("Only GOLD or REVIEWED corrections can become labels")
            lineage = {"adjudication_id": str(row["adjudication_id"]), "occurrence_id": str(row["occurrence_id"]), "run_id": str(row["run_id"]), "field_id": row["field_id"], "element_type": row["element_type"], "evidence_regions": row["evidence_regions"]}
            inserted = c.execute("""INSERT INTO learning_labels(label_id,tenant_id,adjudication_id,idempotency_key,request_digest,label_value,label_schema_version,lineage)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,idempotency_key) DO NOTHING RETURNING label_id""", (label_id, submission.tenant_id, submission.adjudication_id, submission.idempotency_key, submission.request_digest, Jsonb(row["corrected_value"]), submission.label_schema_version, Jsonb(lineage))).fetchone()
            if inserted: return RegistryResult(label_id, True)
            old=c.execute("SELECT label_id,request_digest FROM learning_labels WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE", (submission.tenant_id,submission.idempotency_key)).fetchone()
            if old["request_digest"] != submission.request_digest: raise IdempotencyConflict("Idempotency key was already used with different label content")
            return RegistryResult(old["label_id"], False)

    def create_dataset(self, submission: DatasetSubmission) -> RegistryResult:
        dataset_id=uuid4(); canonical=sorted(str(value) for value in submission.label_ids)
        digest=hashlib.sha256(json.dumps(canonical,separators=(",", ":")).encode()).hexdigest()
        with self.pool.connection() as c, c.transaction():
            found=c.execute("SELECT label_id FROM learning_labels WHERE tenant_id=%s AND label_id=ANY(%s) FOR UPDATE", (submission.tenant_id, list(submission.label_ids))).fetchall()
            if len(found)!=len(set(submission.label_ids)): raise PackageNotFound("Dataset includes missing or cross-tenant label")
            inserted=c.execute("""INSERT INTO dataset_snapshots(dataset_id,tenant_id,idempotency_key,request_digest,dataset_name,label_ids,label_set_sha256,manifest)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,idempotency_key) DO NOTHING RETURNING dataset_id""", (dataset_id,submission.tenant_id,submission.idempotency_key,submission.request_digest,submission.dataset_name,Jsonb(canonical),digest,Jsonb(submission.manifest))).fetchone()
            if inserted:return RegistryResult(dataset_id,True)
            old=c.execute("SELECT dataset_id,request_digest FROM dataset_snapshots WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE",(submission.tenant_id,submission.idempotency_key)).fetchone()
            if old["request_digest"] != submission.request_digest: raise IdempotencyConflict("Idempotency key was already used with different dataset content")
            return RegistryResult(old["dataset_id"],False)

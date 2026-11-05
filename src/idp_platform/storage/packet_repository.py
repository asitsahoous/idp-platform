"""Transactional packet assembly without premature set-level decisions."""

from __future__ import annotations

from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.contracts.packet import (
    PacketDocumentStatus,
    PacketManifest,
    PacketStatus,
    PacketSubmission,
    PacketSubmissionResult,
)
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound


class PacketRepository:
    """Persist packet membership and completeness independently of extraction runs."""

    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def submit_packet(self, submission: PacketSubmission) -> PacketSubmissionResult:
        packet_id = uuid4()
        with self.pool.connection() as connection, connection.transaction():
            inserted = connection.execute(
                """
                INSERT INTO packet_runs(
                    packet_id,tenant_id,idempotency_key,request_digest,sector_id,
                    packet_type_id,packet_version,manifest_digest,status
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'OPEN')
                ON CONFLICT (tenant_id,idempotency_key) DO NOTHING
                RETURNING packet_id,status
                """,
                (
                    packet_id,
                    submission.tenant_id,
                    submission.idempotency_key,
                    submission.request_digest,
                    submission.sector_id,
                    submission.packet_type_id,
                    submission.packet_version,
                    submission.manifest_digest,
                ),
            ).fetchone()
            if inserted:
                connection.execute(
                    "INSERT INTO packet_events(packet_id,event_type,payload) VALUES (%s,%s,%s)",
                    (packet_id, "PACKET_REGISTERED", Jsonb({"status": PacketStatus.OPEN.value})),
                )
                return PacketSubmissionResult(packet_id, PacketStatus.OPEN, True)
            existing = connection.execute(
                """SELECT packet_id,request_digest,status FROM packet_runs
                WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE""",
                (submission.tenant_id, submission.idempotency_key),
            ).fetchone()
            if existing["request_digest"] != submission.request_digest:
                raise IdempotencyConflict("Packet idempotency key was already used with a different request")
            return PacketSubmissionResult(existing["packet_id"], PacketStatus(existing["status"]), False)

    def attach_document(
        self,
        tenant_id: str,
        packet_id: UUID,
        run_id: UUID,
        *,
        provenance: dict[str, object],
    ) -> bool:
        """Attach one extracted document run while deriving its status from that run."""
        with self.pool.connection() as connection, connection.transaction():
            packet = connection.execute(
                "SELECT packet_id FROM packet_runs WHERE packet_id=%s AND tenant_id=%s FOR UPDATE",
                (packet_id, tenant_id),
            ).fetchone()
            if packet is None:
                raise PackageNotFound("Packet not found")
            document = connection.execute(
                """SELECT document_type_id,status FROM package_runs
                WHERE run_id=%s AND tenant_id=%s FOR UPDATE""",
                (run_id, tenant_id),
            ).fetchone()
            if document is None:
                raise PackageNotFound("Document run not found")
            document_status = {
                "COMPLETED": PacketDocumentStatus.COMPLETED,
                "FAILED": PacketDocumentStatus.FAILED,
                "BLOCKED_VERSION_SKEW": PacketDocumentStatus.FAILED,
            }.get(document["status"], PacketDocumentStatus.PROCESSING)
            result = connection.execute(
                """
                INSERT INTO packet_documents(
                    packet_document_id,packet_id,run_id,document_type_id,status,provenance
                ) VALUES (%s,%s,%s,%s,%s,%s)
                ON CONFLICT (packet_id,run_id) DO NOTHING
                RETURNING packet_document_id
                """,
                (
                    uuid4(),
                    packet_id,
                    run_id,
                    document["document_type_id"],
                    document_status.value,
                    Jsonb(provenance),
                ),
            ).fetchone()
            if result is None:
                return False
            connection.execute(
                "INSERT INTO packet_events(packet_id,event_type,payload) VALUES (%s,%s,%s)",
                (
                    packet_id,
                    "PACKET_DOCUMENT_ATTACHED",
                    Jsonb(
                        {
                            "run_id": str(run_id),
                            "document_type_id": document["document_type_id"],
                            "status": document_status.value,
                        }
                    ),
                ),
            )
            return True

    def evaluate_completeness(
        self, tenant_id: str, packet_id: UUID, manifest: PacketManifest, manifest_digest: str
    ) -> dict[str, object]:
        """Mark a packet ready only after every policy-required document is present.

        This method intentionally does *not* execute comparison rules.  Missing
        or still-processing documents result in an explicit incomplete state,
        not a negative compliance finding.
        """
        with self.pool.connection() as connection, connection.transaction():
            packet = connection.execute(
                """SELECT status,manifest_digest FROM packet_runs
                WHERE packet_id=%s AND tenant_id=%s FOR UPDATE""",
                (packet_id, tenant_id),
            ).fetchone()
            if packet is None:
                raise PackageNotFound("Packet not found")
            if packet["manifest_digest"] != manifest_digest:
                raise ValueError("Packet manifest digest does not match the pinned packet")
            documents = connection.execute(
                """SELECT document_type_id,status,run_id FROM packet_documents
                WHERE packet_id=%s ORDER BY created_at,packet_document_id FOR UPDATE""",
                (packet_id,),
            ).fetchall()
            present = {document["document_type_id"] for document in documents}
            missing = [item for item in manifest["required_document_types"] if item not in present]
            incomplete = missing or any(
                document["status"] != PacketDocumentStatus.COMPLETED.value for document in documents
            )
            next_status = PacketStatus.INCOMPLETE if incomplete else PacketStatus.READY_FOR_VERIFICATION
            payload = {
                "missing_document_types": missing,
                "document_runs": [
                    {"run_id": str(document["run_id"]), "document_type_id": document["document_type_id"], "status": document["status"]}
                    for document in documents
                ],
                "comparison_rules_deferred": [rule["rule_id"] for rule in manifest["comparison_rules"]],
            }
            if packet["status"] != next_status.value:
                connection.execute(
                    "UPDATE packet_runs SET status=%s,updated_at=now() WHERE packet_id=%s",
                    (next_status.value, packet_id),
                )
                connection.execute(
                    "INSERT INTO packet_events(packet_id,event_type,payload) VALUES (%s,%s,%s)",
                    (packet_id, "PACKET_COMPLETENESS_EVALUATED", Jsonb({"status": next_status.value, **payload})),
                )
            return {"status": next_status.value, **payload}

    def get_packet(self, tenant_id: str, packet_id: UUID) -> dict | None:
        with self.pool.connection() as connection:
            return connection.execute(
                "SELECT * FROM packet_runs WHERE packet_id=%s AND tenant_id=%s", (packet_id, tenant_id)
            ).fetchone()

    def list_packet_events(self, tenant_id: str, packet_id: UUID) -> list[dict] | None:
        with self.pool.connection() as connection:
            exists = connection.execute(
                "SELECT 1 FROM packet_runs WHERE packet_id=%s AND tenant_id=%s", (packet_id, tenant_id)
            ).fetchone()
            if exists is None:
                return None
            return connection.execute(
                "SELECT event_id,event_type,occurred_at,payload FROM packet_events WHERE packet_id=%s ORDER BY event_id",
                (packet_id,),
            ).fetchall()

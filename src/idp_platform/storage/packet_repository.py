"""Transactional packet assembly without premature set-level decisions."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.contracts.base import ArtifactRef
from idp_platform.contracts.packet import (
    DocumentStage,
    DocumentStageResult,
    DocumentStageSubmission,
    PacketDocumentResult,
    StageDisposition,
    PacketDocumentStatus,
    PacketManifest,
    PacketStatus,
    PacketSubmission,
    PacketSubmissionResult,
)
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound
from idp_platform.packets.comparisons import ComparisonInputError
from idp_platform.rules.engine import evaluate_rulebook_rules
from idp_platform.rules.registry import resolve_rule_catalog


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

    @staticmethod
    def _digest(payload: dict) -> str:
        return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    @staticmethod
    def _packet(connection, tenant_id: str, packet_id: UUID) -> dict:
        packet = connection.execute(
            "SELECT * FROM packet_runs WHERE packet_id=%s AND tenant_id=%s FOR UPDATE",
            (packet_id, tenant_id),
        ).fetchone()
        if packet is None:
            raise PackageNotFound("Packet not found")
        return packet

    @staticmethod
    def _document(connection, packet_id: UUID, packet_document_id: UUID) -> dict:
        document = connection.execute(
            "SELECT * FROM packet_documents WHERE packet_id=%s AND packet_document_id=%s FOR UPDATE",
            (packet_id, packet_document_id),
        ).fetchone()
        if document is None:
            raise PackageNotFound("Packet document not found")
        return document

    @staticmethod
    def _pages(pages: tuple[int, ...]) -> None:
        if (not pages or any(type(page) is not int or not 1 <= page <= 2_147_483_647 for page in pages)
                or tuple(sorted(set(pages))) != pages):
            raise ValueError("Original pages must be unique source-order integers from 1 through 2147483647")

    @staticmethod
    def _event(connection, packet_id: UUID, event_type: str, payload: dict) -> None:
        connection.execute(
            "INSERT INTO packet_events(packet_id,event_type,payload) VALUES (%s,%s,%s)",
            (packet_id, event_type, Jsonb(payload)),
        )

    def register_document(
        self, tenant_id: str, packet_id: UUID, *, idempotency_key: str,
        source_artifact: ArtifactRef, original_pages: tuple[int, ...], provenance: dict[str, object],
    ) -> PacketDocumentResult:
        """Register one logical document before knowing its type or extraction run."""
        self._pages(original_pages)
        if not idempotency_key.strip() or len(idempotency_key) > 200:
            raise ValueError("Idempotency-Key must contain 1–200 characters")
        if not provenance:
            raise ValueError("Document provenance is required")
        artifact = asdict(source_artifact)
        if (not source_artifact.artifact_id.strip() or len(source_artifact.sha256) != 64
                or any(char not in '0123456789abcdef' for char in source_artifact.sha256)
                or not source_artifact.media_type.strip() or type(source_artifact.byte_length) is not int
                or source_artifact.byte_length < 1):
            raise ValueError("Source artifact must include an immutable SHA-256 reference and positive length")
        digest = self._digest({"source_artifact": artifact, "original_pages": original_pages, "provenance": provenance})
        with self.pool.connection() as connection, connection.transaction():
            self._packet(connection, tenant_id, packet_id)
            existing = connection.execute(
                "SELECT packet_document_id,request_digest FROM packet_documents WHERE packet_id=%s AND idempotency_key=%s",
                (packet_id, idempotency_key.strip()),
            ).fetchone()
            if existing:
                if existing["request_digest"] != digest:
                    raise IdempotencyConflict("Document registration key was already used with a different request")
                return PacketDocumentResult(existing["packet_document_id"], False)
            document_id = uuid4()
            connection.execute(
                """INSERT INTO packet_documents(packet_document_id,packet_id,status,provenance,source_artifact,
                   original_pages,idempotency_key,request_digest) VALUES (%s,%s,'RECEIVED',%s,%s,%s,%s,%s)""",
                (document_id, packet_id, Jsonb(provenance), Jsonb(artifact), list(original_pages), idempotency_key.strip(), digest),
            )
            self._event(connection, packet_id, "PACKET_DOCUMENT_REGISTERED", {"packet_document_id": str(document_id)})
            self._invalidate_readiness(connection, packet_id)
            return PacketDocumentResult(document_id, True)

    def attach_document(
        self, tenant_id: str, packet_id: UUID, run_id: UUID, *, provenance: dict[str, object],
        original_pages: tuple[int, ...] = (),
    ) -> bool:
        """Compatibility intake for an existing run; absent page/stage evidence stays incomplete.

        Legacy attachments have no original-page declaration. Do not invent one
        from the parser or accept a caller-provided packet-document status.
        """
        if original_pages:
            self._pages(original_pages)
        with self.pool.connection() as connection, connection.transaction():
            packet = self._packet(connection, tenant_id, packet_id)
            package = connection.execute(
                "SELECT * FROM package_runs WHERE run_id=%s AND tenant_id=%s FOR SHARE", (run_id, tenant_id),
            ).fetchone()
            if package is None:
                raise PackageNotFound("Document run not found")
            if package["sector_id"] != packet["sector_id"]:
                raise ValueError("Document run sector does not match the packet")
            inserted = connection.execute(
                """INSERT INTO packet_documents(packet_document_id,packet_id,run_id,document_type_id,status,
                   provenance,source_artifact,original_pages) VALUES (%s,%s,%s,%s,'RECEIVED',%s,%s,%s)
                   ON CONFLICT (packet_id,run_id) DO NOTHING RETURNING packet_document_id""",
                (uuid4(), packet_id, run_id, package["document_type_id"], Jsonb(provenance),
                 Jsonb(package["source_artifact"]), list(original_pages)),
            ).fetchone()
            if inserted is None:
                return False
            self._event(connection, packet_id, "PACKET_DOCUMENT_ATTACHED", {
                "packet_document_id": str(inserted["packet_document_id"]), "run_id": str(run_id),
                "document_type_id": package["document_type_id"], "status": "RECEIVED",
            })
            self._invalidate_readiness(connection, packet_id)
            return True

    def link_document_run(self, tenant_id: str, packet_id: UUID, packet_document_id: UUID, run_id: UUID) -> bool:
        """Bind an extraction exactly once, checking its immutable source and type."""
        with self.pool.connection() as connection, connection.transaction():
            packet = self._packet(connection, tenant_id, packet_id)
            document = self._document(connection, packet_id, packet_document_id)
            package = connection.execute(
                "SELECT * FROM package_runs WHERE run_id=%s AND tenant_id=%s FOR SHARE", (run_id, tenant_id),
            ).fetchone()
            if package is None:
                raise PackageNotFound("Document run not found")
            if document["run_id"] is not None:
                if document["run_id"] != run_id:
                    raise IdempotencyConflict("Packet document already has an immutable extraction run")
                return False
            if package["sector_id"] != packet["sector_id"] or package["source_artifact"] != document["source_artifact"]:
                raise ValueError("Extraction run source or sector does not match the packet document")
            if connection.execute(
                "SELECT 1 FROM packet_documents WHERE packet_id=%s AND run_id=%s", (packet_id, run_id)
            ).fetchone():
                raise IdempotencyConflict("Extraction run is already attached to this packet")
            classification = connection.execute(
                """SELECT disposition,document_type_id FROM document_stage_records
                   WHERE packet_document_id=%s AND stage='CLASSIFICATION' ORDER BY sequence DESC LIMIT 1""",
                (packet_document_id,),
            ).fetchone()
            if (classification is None or classification["disposition"] != "KNOWN"
                    or classification["document_type_id"] != package["document_type_id"]):
                raise ValueError("Linking an extraction requires matching KNOWN classification")
            connection.execute(
                "UPDATE packet_documents SET run_id=%s,document_type_id=%s,updated_at=now() WHERE packet_document_id=%s",
                (run_id, package["document_type_id"], packet_document_id),
            )
            self._event(connection, packet_id, "PACKET_DOCUMENT_RUN_LINKED", {
                "packet_document_id": str(packet_document_id), "run_id": str(run_id),
            })
            self._invalidate_readiness(connection, packet_id)
            return True

    def record_document_stage(self, submission: DocumentStageSubmission) -> DocumentStageResult:
        """Serialize appends per packet; retries never replace or duplicate a result."""
        if not submission.idempotency_key.strip() or len(submission.idempotency_key) > 200:
            raise ValueError("Idempotency-Key must contain 1–200 characters")
        if not submission.provenance:
            raise ValueError("Stage provenance is required")
        if submission.disposition != StageDisposition.KNOWN and not (submission.reason_code or "").strip():
            raise ValueError("Non-KNOWN stage results require a reason_code")
        candidates = submission.candidate_document_types
        if len(set(candidates)) != len(candidates) or any(not item.strip() for item in candidates):
            raise ValueError("Classification candidates must be distinct nonempty document types")
        if submission.stage == DocumentStage.CLASSIFICATION:
            if submission.resolved_pages:
                raise ValueError("Classification cannot declare segmentation pages")
            if submission.disposition == StageDisposition.KNOWN:
                if not (submission.document_type_id or "").strip() or candidates:
                    raise ValueError("KNOWN classification requires one selected type and no candidates")
            elif submission.document_type_id is not None:
                raise ValueError("Unresolved classification cannot select a document type")
            if submission.disposition == StageDisposition.AMBIGUOUS and len(candidates) < 2:
                raise ValueError("AMBIGUOUS classification requires at least two candidates")
        elif submission.stage == DocumentStage.SEGMENTATION:
            if submission.document_type_id is not None or candidates:
                raise ValueError("Segmentation cannot select a document type")
            if submission.resolved_pages:
                self._pages(submission.resolved_pages)
            if submission.disposition != StageDisposition.KNOWN and submission.resolved_pages:
                raise ValueError("Unresolved segmentation cannot declare resolved pages")
        else:
            raise ValueError("Unsupported document stage")
        payload = {key: value for key, value in asdict(submission).items()
                   if key not in {"tenant_id", "packet_id", "packet_document_id", "idempotency_key"}}
        digest = self._digest(payload)
        with self.pool.connection() as connection, connection.transaction():
            self._packet(connection, submission.tenant_id, submission.packet_id)
            document = self._document(connection, submission.packet_id, submission.packet_document_id)
            existing = connection.execute(
                "SELECT stage_record_id,request_digest FROM document_stage_records WHERE packet_document_id=%s AND idempotency_key=%s",
                (submission.packet_document_id, submission.idempotency_key.strip()),
            ).fetchone()
            if existing:
                if existing["request_digest"] != digest:
                    raise IdempotencyConflict("Stage idempotency key was already used with a different request")
                return DocumentStageResult(existing["stage_record_id"], False)
            if submission.stage == DocumentStage.SEGMENTATION and submission.disposition == StageDisposition.KNOWN:
                if not document["original_pages"] or list(submission.resolved_pages) != document["original_pages"]:
                    raise ValueError("KNOWN segmentation must resolve exactly the immutable original pages")
            if (submission.stage == DocumentStage.CLASSIFICATION and submission.disposition == StageDisposition.KNOWN
                    and document["document_type_id"] is not None and submission.document_type_id != document["document_type_id"]):
                raise ValueError("Classification type does not match the pinned extraction run")
            record_id = uuid4()
            connection.execute(
                """INSERT INTO document_stage_records(stage_record_id,packet_document_id,idempotency_key,request_digest,
                   stage,disposition,source_artifact,original_pages,document_type_id,candidate_document_types,
                   resolved_pages,reason_code,provenance) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (record_id, submission.packet_document_id, submission.idempotency_key.strip(), digest,
                 submission.stage.value, submission.disposition.value, Jsonb(document["source_artifact"]),
                 document["original_pages"], submission.document_type_id, list(candidates),
                 list(submission.resolved_pages), submission.reason_code, Jsonb(submission.provenance)),
            )
            self._event(connection, submission.packet_id, "DOCUMENT_STAGE_RECORDED", {
                "packet_document_id": str(submission.packet_document_id), "stage_record_id": str(record_id),
                "stage": submission.stage.value, "disposition": submission.disposition.value,
            })
            self._invalidate_readiness(connection, submission.packet_id)
            return DocumentStageResult(record_id, True)

    @staticmethod
    def _invalidate_readiness(connection, packet_id: UUID) -> None:
        # An append or attachment invalidates the previous completeness snapshot.
        connection.execute(
            """UPDATE packet_runs SET status='INCOMPLETE',updated_at=now()
               WHERE packet_id=%s AND status IN ('READY_FOR_VERIFICATION','REVIEW_REQUIRED','COMPLETED')""", (packet_id,),
        )

    @staticmethod
    def _documents(connection, packet_id: UUID) -> list[dict]:
        rows = connection.execute(
            """SELECT d.*,p.status AS package_status,
               c.disposition AS classification_disposition,c.document_type_id AS classified_document_type_id,
               s.disposition AS segmentation_disposition,e.payload->>'acceptance_state' AS package_acceptance_state
               FROM packet_documents d LEFT JOIN package_runs p ON p.run_id=d.run_id
               LEFT JOIN LATERAL (SELECT disposition,document_type_id FROM document_stage_records
                 WHERE packet_document_id=d.packet_document_id AND stage='CLASSIFICATION' ORDER BY sequence DESC LIMIT 1) c ON true
               LEFT JOIN LATERAL (SELECT disposition FROM document_stage_records
                 WHERE packet_document_id=d.packet_document_id AND stage='SEGMENTATION' ORDER BY sequence DESC LIMIT 1) s ON true
               LEFT JOIN LATERAL (SELECT payload FROM execution_events WHERE run_id=d.run_id AND event_type='EXECUTION_COMPLETED'
                 ORDER BY event_id DESC LIMIT 1) e ON true
               WHERE d.packet_id=%s ORDER BY d.created_at,d.packet_document_id""", (packet_id,),
        ).fetchall()
        for row in rows:
            classification, segmentation = row["classification_disposition"], row["segmentation_disposition"]
            # Evaluate stages in pipeline order. Downstream results remain
            # inspectable but cannot mask an earlier unresolved stage.
            if classification is None:
                status = PacketDocumentStatus.RECEIVED
            elif classification == "FAILED":
                status = PacketDocumentStatus.FAILED
            elif classification != "KNOWN":
                status = PacketDocumentStatus.CLASSIFICATION_EXCEPTION
            elif row["document_type_id"] is not None and row["classified_document_type_id"] != row["document_type_id"]:
                status = PacketDocumentStatus.CLASSIFICATION_EXCEPTION
            elif segmentation is None:
                status = PacketDocumentStatus.RECEIVED
            elif segmentation == "FAILED":
                status = PacketDocumentStatus.FAILED
            elif segmentation != "KNOWN":
                status = PacketDocumentStatus.SEGMENTATION_EXCEPTION
            elif row["package_status"] in {"FAILED", "BLOCKED_VERSION_SKEW"}:
                status = PacketDocumentStatus.FAILED
            elif row["package_status"] == "COMPLETED":
                status = (PacketDocumentStatus.COMPLETED if row["package_acceptance_state"] in {"AUTO_ACCEPTED", "ACCEPTED_AFTER_REVIEW"}
                          else PacketDocumentStatus.FAILED if row["package_acceptance_state"] in {"REJECTED", "EXCEPTIONED"}
                          else PacketDocumentStatus.PROCESSING)
            else:
                status = PacketDocumentStatus.PROCESSING
            row["status"] = status.value
            row["acceptance_state"] = row["package_acceptance_state"] if status == PacketDocumentStatus.COMPLETED else "NOT_EVALUATED"
        return rows

    def evaluate_completeness(self, tenant_id: str, packet_id: UUID, manifest: PacketManifest, manifest_digest: str) -> dict[str, object]:
        """Require both resolved stages and an accepted durable package result.

        This boundary cannot execute comparisons, reject, or auto-accept a packet.
        Document statuses are computed fresh so a worker completion after intake
        never leaves the packet using its old attachment-time status.
        """
        with self.pool.connection() as connection, connection.transaction():
            packet = self._packet(connection, tenant_id, packet_id)
            if packet["manifest_digest"] != manifest_digest:
                raise ValueError("Packet manifest digest does not match the pinned packet")
            documents = self._documents(connection, packet_id)
            present = {document["classified_document_type_id"] if document["classification_disposition"] == "KNOWN"
                       else document["document_type_id"] for document in documents
                       if document["classification_disposition"] in {None, "KNOWN"}}
            missing = [item for item in manifest["required_document_types"] if item not in present]
            incomplete = bool(missing) or not documents or any(document["status"] != "COMPLETED" for document in documents)
            next_status = PacketStatus.INCOMPLETE if incomplete else PacketStatus.READY_FOR_VERIFICATION
            payload = {
                "missing_document_types": missing,
                "document_runs": [{"packet_document_id": str(d["packet_document_id"]),
                    "run_id": str(d["run_id"]) if d["run_id"] else None,
                    "document_type_id": d["classified_document_type_id"], "status": d["status"],
                    "classification_disposition": d["classification_disposition"],
                    "segmentation_disposition": d["segmentation_disposition"], "acceptance_state": d["acceptance_state"]}
                    for d in documents],
                "comparison_rules_deferred": [rule["rule_id"] for rule in manifest["comparison_rules"]],
            }
            for document in documents:
                connection.execute("UPDATE packet_documents SET status=%s,updated_at=now() WHERE packet_document_id=%s AND status<>%s",
                                   (document["status"], document["packet_document_id"], document["status"]))
            if packet["status"] != next_status.value:
                connection.execute("UPDATE packet_runs SET status=%s,updated_at=now() WHERE packet_id=%s", (next_status.value, packet_id))
                self._event(connection, packet_id, "PACKET_COMPLETENESS_EVALUATED", {"status": next_status.value, **payload})
            return {"status": next_status.value, **payload}

    @staticmethod
    def _verified_manifest(root: Path, artifact_id: str, sha256: str) -> dict:
        """Load a completed-run manifest only after its event pin verifies."""
        path = (root / artifact_id).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ComparisonInputError("Completed manifest artifact is unavailable")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ComparisonInputError("Completed manifest artifact digest mismatch")
        try:
            value = json.loads(data)
        except json.JSONDecodeError as exc:
            raise ComparisonInputError("Completed manifest is not valid JSON") from exc
        if not isinstance(value, dict) or not isinstance(value.get("extraction"), dict):
            raise ComparisonInputError("Completed manifest lacks extraction data")
        return value

    def evaluate_comparisons(
        self, tenant_id: str, packet_id: UUID, manifest: PacketManifest, manifest_digest: str, artifact_root: Path,
    ) -> dict[str, object]:
        """Persist deterministic comparison results after complete document assembly.

        A finding is only a reviewer-facing candidate.  This method never
        accepts or rejects a packet, and a missing/tampered source manifest
        fails before any comparison result is stored.
        """
        completeness = self.evaluate_completeness(tenant_id, packet_id, manifest, manifest_digest)
        if completeness["status"] not in {PacketStatus.READY_FOR_VERIFICATION.value, PacketStatus.REVIEW_REQUIRED.value}:
            raise ComparisonInputError("Packet comparisons require every required document to be completed")
        with self.pool.connection() as connection, connection.transaction():
            packet = self._packet(connection, tenant_id, packet_id)
            if packet["manifest_digest"] != manifest_digest:
                raise ValueError("Packet manifest digest does not match the pinned packet")
            documents = self._documents(connection, packet_id)
            by_type: dict[str, dict] = {}
            for document in documents:
                document_type = document["classified_document_type_id"]
                if document_type in by_type:
                    raise ComparisonInputError(f"Packet has duplicate completed document type: {document_type}")
                by_type[document_type] = document
            extractions: dict[str, dict] = {}
            source_pins: list[dict[str, str]] = []
            for document_type in manifest["required_document_types"]:
                document = by_type.get(document_type)
                if document is None or document["status"] != PacketDocumentStatus.COMPLETED.value or document["run_id"] is None:
                    raise ComparisonInputError(f"Packet has no completed {document_type} document")
                completed = connection.execute(
                    """SELECT payload FROM execution_events WHERE run_id=%s AND event_type='EXECUTION_COMPLETED'
                       ORDER BY event_id DESC LIMIT 1""", (document["run_id"],),
                ).fetchone()
                if completed is None:
                    raise ComparisonInputError(f"Completed {document_type} run has no immutable manifest event")
                payload = completed["payload"]
                artifact_id, sha256 = payload.get("manifest_artifact_id"), payload.get("manifest_sha256")
                if not isinstance(artifact_id, str) or not isinstance(sha256, str):
                    raise ComparisonInputError(f"Completed {document_type} run has no manifest pin")
                completed_manifest = self._verified_manifest(artifact_root, artifact_id, sha256)
                extractions[document_type] = completed_manifest["extraction"]
                source_pins.append({"document_type_id": document_type, "artifact_id": artifact_id, "sha256": sha256})
            rulebook_id = manifest.get("rulebook_id", "ucp_isbp_lc_v1")
            catalog, _ = resolve_rule_catalog(sector_id=packet["sector_id"], rulebook_id=rulebook_id, version="1")
            rule_order = [str(rule["rule_id"]) for rule in manifest["comparison_rules"]]
            outcomes = evaluate_rulebook_rules(catalog, rule_order, extractions)
            persisted: list[dict[str, object]] = []
            for rule, outcome in zip(manifest["comparison_rules"], outcomes, strict=True):
                if rule["rule_id"] != outcome["rule_id"]:
                    raise ComparisonInputError("Packet comparison implementation does not match its pinned manifest")
                payload = {"manifest_digest": manifest_digest, "source_manifests": source_pins, "rule": rule, "outcome": outcome}
                digest = self._digest(payload)
                existing = connection.execute(
                    """SELECT result_id,disposition FROM packet_comparison_results
                       WHERE packet_id=%s AND rule_id=%s AND rule_version=%s AND request_digest=%s""",
                    (packet_id, rule["rule_id"], rule["version"], digest),
                ).fetchone()
                if existing:
                    persisted.append({"rule_id": rule["rule_id"], "result_id": str(existing["result_id"]),
                                      "disposition": existing["disposition"], "created": False})
                    continue
                result_id = uuid4()
                connection.execute(
                    """INSERT INTO packet_comparison_results(result_id,packet_id,rule_id,rule_version,request_digest,
                       disposition,reason_code,evidence,detail) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (result_id, packet_id, rule["rule_id"], rule["version"], digest, outcome["disposition"],
                     outcome["reason_code"], Jsonb(outcome["evidence"]), Jsonb({"required_coverage": outcome.get("required_coverage"), "source_manifests": source_pins})),
                )
                if outcome["disposition"] == "REVIEW_CANDIDATE":
                    connection.execute(
                        """INSERT INTO packet_findings(finding_id,packet_id,result_id,rule_id,reason_code,evidence,status)
                           VALUES (%s,%s,%s,%s,%s,%s,'OPEN')""",
                        (uuid4(), packet_id, result_id, rule["rule_id"], outcome["reason_code"], Jsonb(outcome["evidence"])),
                    )
                persisted.append({"rule_id": rule["rule_id"], "result_id": str(result_id),
                                  "disposition": outcome["disposition"], "created": True})
            has_candidates = any(item["disposition"] == "REVIEW_CANDIDATE" for item in persisted)
            next_status = PacketStatus.REVIEW_REQUIRED if has_candidates else PacketStatus.READY_FOR_VERIFICATION
            if packet["status"] != next_status.value:
                connection.execute("UPDATE packet_runs SET status=%s,updated_at=now() WHERE packet_id=%s", (next_status.value, packet_id))
            if any(item["created"] for item in persisted):
                self._event(connection, packet_id, "PACKET_COMPARISONS_EVALUATED", {
                    "status": next_status.value, "results": persisted,
                })
            return {"status": next_status.value, "results": persisted}

    def list_findings(self, tenant_id: str, packet_id: UUID) -> list[dict]:
        with self.pool.connection() as connection, connection.transaction():
            self._packet(connection, tenant_id, packet_id)
            return connection.execute(
                "SELECT finding_id,result_id,rule_id,reason_code,evidence,status,created_at FROM packet_findings WHERE packet_id=%s ORDER BY created_at,finding_id",
                (packet_id,),
            ).fetchall()

    def get_packet(self, tenant_id: str, packet_id: UUID) -> dict | None:
        with self.pool.connection() as connection:
            return connection.execute("SELECT * FROM packet_runs WHERE packet_id=%s AND tenant_id=%s", (packet_id, tenant_id)).fetchone()

    def list_documents(self, tenant_id: str, packet_id: UUID) -> list[dict]:
        with self.pool.connection() as connection, connection.transaction():
            self._packet(connection, tenant_id, packet_id)
            return self._documents(connection, packet_id)

    def list_document_stages(self, tenant_id: str, packet_id: UUID, packet_document_id: UUID) -> list[dict]:
        with self.pool.connection() as connection, connection.transaction():
            self._packet(connection, tenant_id, packet_id)
            self._document(connection, packet_id, packet_document_id)
            return connection.execute(
                "SELECT * FROM document_stage_records WHERE packet_document_id=%s ORDER BY sequence", (packet_document_id,),
            ).fetchall()

    def list_packet_events(self, tenant_id: str, packet_id: UUID) -> list[dict] | None:
        with self.pool.connection() as connection:
            exists = connection.execute("SELECT 1 FROM packet_runs WHERE packet_id=%s AND tenant_id=%s", (packet_id, tenant_id)).fetchone()
            if exists is None:
                return None
            return connection.execute("SELECT event_id,event_type,occurred_at,payload FROM packet_events WHERE packet_id=%s ORDER BY event_id", (packet_id,)).fetchall()

"""M3 stage acceptance against a fresh, retained PostgreSQL database."""

from __future__ import annotations

import hashlib
import json
import os
import unittest
from datetime import UTC, datetime
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlparse
from uuid import UUID, uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi.testclient import TestClient

from idp_platform.api.app import app
from idp_platform.auth import mint_local_test_token
from idp_platform.config import get_settings
from idp_platform.contracts.base import ArtifactRef
from idp_platform.contracts.packet import DocumentStage, DocumentStageSubmission, PacketSubmission, StageDisposition
from idp_platform.domains.registry import resolve_packet_manifest
from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.execution_repository import ExecutionRepository, IdempotencyConflict, PackageNotFound, PackageSubmission
from idp_platform.storage.packet_repository import PacketRepository


class M3StageRecordsAcceptanceTests(unittest.TestCase):
    oidc_key = "acceptance-test-key-which-is-at-least-32-bytes"

    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ.get("IDP_ACCEPTANCE_DATABASE_URL", "")
        if not urlparse(cls.database_url).path.lstrip("/").startswith("idp_acceptance_"):
            raise RuntimeError("M3 acceptance requires an isolated idp_acceptance_ PostgreSQL database")
        apply_migrations(cls.database_url)
        cls.pool = create_pool(cls.database_url)
        cls.packets = PacketRepository(cls.pool)
        cls.packages = ExecutionRepository(cls.pool)
        cls.manifest, cls.digest = resolve_packet_manifest("trade_finance", "letter_of_credit", "v1")

    @classmethod
    def tearDownClass(cls):
        cls.pool.close()

    def _packet(self):
        return self.packets.submit_packet(PacketSubmission(
            "stage-tenant", uuid4().hex, uuid4().hex, "trade_finance", "letter_of_credit", "v1", self.digest,
        )).packet_id

    def _api_environment(self) -> dict[str, str]:
        return {
            "IDP_DATABASE_URL": self.database_url, "IDP_ENV": "test",
            "IDP_OIDC_TEST_MODE": "true", "IDP_OIDC_HS256_TEST_KEY": self.oidc_key,
        }

    def _api_headers(self, *, tenant: str = "stage-tenant", x_tenant: str | None = None,
                     roles: tuple[str, ...] = ("reviewer", "admin")) -> dict[str, str]:
        token = mint_local_test_token(
            key=self.oidc_key, issuer="https://local-idp.test", audience="idp-platform",
            subject=f"{tenant}-reviewer", tenant_id=tenant, roles=roles,
            consent=("TENANT_TRAINING_ALLOWED",), permissions=("candidate_generation",),
        )
        return {"Authorization": f"Bearer {token}", "X-Tenant-ID": x_tenant or tenant, "Idempotency-Key": uuid4().hex}

    def _document(self, packet_id, *, pages=(2, 5)):
        content = uuid4().bytes
        artifact = ArtifactRef(f"stage-acceptance/{uuid4().hex}", hashlib.sha256(content).hexdigest(), "application/pdf", len(content))
        result = self.packets.register_document(
            "stage-tenant", packet_id, idempotency_key=uuid4().hex, source_artifact=artifact,
            original_pages=pages, provenance={"source": "synthetic-acceptance", "original_upload": artifact.artifact_id},
        )
        return result.packet_document_id, artifact

    def _stage(self, packet_id, document_id, stage, disposition=StageDisposition.KNOWN, **kwargs):
        return DocumentStageSubmission(
            tenant_id="stage-tenant", packet_id=packet_id, packet_document_id=document_id,
            idempotency_key=uuid4().hex, stage=stage, disposition=disposition,
            provenance={"provider": "acceptance", "version": "1"},
            reason_code="uncertain_source" if disposition != StageDisposition.KNOWN else None, **kwargs,
        )

    def _run(self, document_type, artifact):
        return self.packages.submit_package(PackageSubmission(
            tenant_id="stage-tenant", idempotency_key=uuid4().hex, request_digest=uuid4().hex,
            source_artifact=asdict(artifact), sector_id="trade_finance", document_type_id=document_type,
            type_version="v1", type_digest="acceptance-only", execution_context={"synthetic": True},
        )).run_id

    def _resolve(self, packet_id, document_id, document_type):
        self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.CLASSIFICATION, document_type_id=document_type))
        self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.SEGMENTATION, resolved_pages=(2, 5)))

    def _complete(self, run_id, acceptance="AUTO_ACCEPTED"):
        lease = self.packages.acquire_execution_lease(run_id, "stage-acceptance", 60)
        self.assertTrue(self.packages.complete_execution(run_id, lease["fencing_token"], lease["generation"], {
            "acceptance_state": acceptance, "manifest_artifact_id": f"acceptance/{run_id}", "manifest_sha256": "a" * 64,
        }))

    def _complete_packet(self, *, rejected=False, complete=True):
        packet_id = self._packet()
        documents = []
        for index, document_type in enumerate(self.manifest["required_document_types"]):
            document_id, artifact = self._document(packet_id)
            self._resolve(packet_id, document_id, document_type)
            run_id = self._run(document_type, artifact)
            self.assertTrue(self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id))
            if complete:
                self._complete(run_id, "REJECTED" if rejected and index == 0 else "AUTO_ACCEPTED")
            documents.append((document_id, artifact, run_id))
        return packet_id, documents

    def _evaluate(self, packet_id):
        return self.packets.evaluate_completeness("stage-tenant", packet_id, self.manifest, self.digest)

    @staticmethod
    def _comparison_field(value, element_id):
        return {"normalized_value": value, "null_reason": None,
                "evidence": [{"element_id": element_id, "page": 1, "bbox": [1, 1, 2, 2], "quote": str(value)}]}

    def test_completed_letter_of_credit_packet_persists_evidence_linked_review_finding(self):
        packet_id = self._packet()
        extractions = {
            "documentary_credit": {
                "beneficiary_name": self._comparison_field("MERIDIAN TEXTILE LTD", "lc1"),
                "currency": self._comparison_field("USD", "lc2"),
                "credit_amount": self._comparison_field("13000.00", "lc3"),
                "amount_tolerance_percent": self._comparison_field("5.00", "lc4"),
                "port_of_loading": self._comparison_field("INMAA", "lc5"),
                "port_of_discharge": self._comparison_field("USLAX", "lc6"),
            },
            "bill_of_lading": {"port_of_loading": self._comparison_field("INMAA", "b1"), "port_of_discharge": self._comparison_field("USLAX", "b2"), "gross_weight_kg": self._comparison_field("9903.00", "b3")},
            "commercial_invoice": {"port_of_loading": self._comparison_field("INMAA", "i1"), "port_of_discharge": self._comparison_field("USLAX", "i2"), "beneficiary_name": self._comparison_field("MERIDIAN TEXTILE LTD", "i3"), "currency": self._comparison_field("USD", "i4"), "invoice_total": self._comparison_field("12500.00", "i5")},
            "packing_list": {"gross_weight_kg": self._comparison_field("9903.00", "p1")},
            "certificate_of_origin": {"beneficiary_name": self._comparison_field("MERIDIAN TEXTILES PRIVATE LIMITED", "c1")},
            "insurance_document": {"currency": self._comparison_field("USD", "n1"), "coverage_amount": self._comparison_field("13750.00", "n2"), "coverage_basis_percent": self._comparison_field("110.00", "n3")},
        }
        with TemporaryDirectory(prefix="idp-packet-manifests-") as root:
            artifact_root = Path(root)
            for document_type in self.manifest["required_document_types"]:
                document_id, artifact = self._document(packet_id)
                self._resolve(packet_id, document_id, document_type)
                run_id = self._run(document_type, artifact)
                self.assertTrue(self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id))
                data = json.dumps({"extraction": extractions[document_type]}, sort_keys=True).encode()
                artifact_id = f"runs/{run_id}/manifest.json"
                target = artifact_root / artifact_id
                target.parent.mkdir(parents=True)
                target.write_bytes(data)
                digest = hashlib.sha256(data).hexdigest()
                lease = self.packages.acquire_execution_lease(run_id, "comparison-acceptance", 60)
                self.assertTrue(self.packages.complete_execution(run_id, lease["fencing_token"], lease["generation"], {
                    "acceptance_state": "AUTO_ACCEPTED", "manifest_artifact_id": artifact_id, "manifest_sha256": digest,
                }))
            result = self.packets.evaluate_comparisons("stage-tenant", packet_id, self.manifest, self.digest, artifact_root)
            self.assertEqual(result["status"], "REVIEW_REQUIRED")
            self.assertEqual(
                [entry["disposition"] for entry in result["results"]],
                ["PASS", "PASS", "PASS", "PASS", "PASS", "REVIEW_CANDIDATE", "PASS"],
            )
            replay = self.packets.evaluate_comparisons("stage-tenant", packet_id, self.manifest, self.digest, artifact_root)
            self.assertTrue(all(not entry["created"] for entry in replay["results"]))
            findings = self.packets.list_findings("stage-tenant", packet_id)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0]["reason_code"], "BENEFICIARY_NAME_VARIANCE")
            self.assertEqual([item["field_id"] for item in findings[0]["evidence"]], ["beneficiary_name", "beneficiary_name"])
            self.assertEqual(self.packets.get_packet("stage-tenant", packet_id)["status"], "REVIEW_REQUIRED")

    def test_008_upgrades_existing_membership_without_inventing_pages_or_stages(self):
        schema = f"m3_upgrade_{uuid4().hex}"
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        upgrade_url = make_conninfo(self.database_url, options=f"-c search_path={schema}")
        migrations = Path(__file__).resolve().parents[2] / "src/idp_platform/storage/migrations"
        with TemporaryDirectory(prefix="idp-legacy-migrations-") as directory:
            for migration in sorted(migrations.glob("00[1-7]_*.sql")):
                (Path(directory) / migration.name).write_text(migration.read_text())
            self.assertEqual(len(apply_migrations(upgrade_url, Path(directory))), 7)
        pool = create_pool(upgrade_url)
        try:
            packages, packets = ExecutionRepository(pool), PacketRepository(pool)
            packet_id = packets.submit_packet(PacketSubmission(
                "legacy-tenant", uuid4().hex, uuid4().hex, "trade_finance", "letter_of_credit", "v1", self.digest,
            )).packet_id
            artifact = {"artifact_id": "original-upload", "sha256": "d" * 64}
            document_ids = []
            for document_type in self.manifest["required_document_types"]:
                run_id = packages.submit_package(PackageSubmission(
                    "legacy-tenant", uuid4().hex, uuid4().hex, artifact, "trade_finance", document_type, "v1", "pin", {},
                )).run_id
                lease = packages.acquire_execution_lease(run_id, "legacy-upgrade-test", 60)
                self.assertTrue(packages.complete_execution(run_id, lease["fencing_token"], lease["generation"], {"acceptance_state": "AUTO_ACCEPTED"}))
                document_id = uuid4()
                document_ids.append(document_id)
                with pool.connection() as connection:
                    connection.execute(
                        """INSERT INTO packet_documents(packet_document_id,packet_id,run_id,document_type_id,status,provenance)
                           VALUES (%s,%s,%s,%s,'COMPLETED','{\"classification\":\"declared\"}'::jsonb)""",
                        (document_id, packet_id, run_id, document_type),
                    )
            # Seed a valid 007 ready packet: every required document and package
            # is completed, and the old completeness event remains immutable.
            with pool.connection() as connection:
                connection.execute("UPDATE packet_runs SET status='READY_FOR_VERIFICATION' WHERE packet_id=%s", (packet_id,))
                connection.execute(
                    """INSERT INTO packet_events(packet_id,event_type,payload)
                       VALUES (%s,'PACKET_COMPLETENESS_EVALUATED','{\"status\":\"READY_FOR_VERIFICATION\",\"missing_document_types\":[]}'::jsonb)""",
                    (packet_id,),
                )
                prior_events = connection.execute("SELECT * FROM packet_events WHERE packet_id=%s ORDER BY event_id", (packet_id,)).fetchall()
                self.assertEqual(connection.execute("SELECT status FROM packet_runs WHERE packet_id=%s", (packet_id,)).fetchone()["status"], "READY_FOR_VERIFICATION")
            migration_dir = Path(__file__).resolve().parents[2] / "src" / "idp_platform" / "storage" / "migrations"
            # Every migration after the 007 baseline must apply, in order.
            self.assertEqual(apply_migrations(upgrade_url), [
                path.name for path in sorted(migration_dir.glob("*.sql")) if path.name >= "008"
            ])
            # Inspect stored state before calling a repository method that could
            # refresh completeness: the migration itself must invalidate it.
            with pool.connection() as connection:
                self.assertEqual(connection.execute("SELECT status FROM packet_runs WHERE packet_id=%s", (packet_id,)).fetchone()["status"], "INCOMPLETE")
                events = connection.execute("SELECT * FROM packet_events WHERE packet_id=%s ORDER BY event_id", (packet_id,)).fetchall()
            self.assertEqual(events[:-1], prior_events)
            self.assertEqual(events[-1]["event_type"], "PACKET_READINESS_INVALIDATED")
            self.assertEqual(events[-1]["payload"], {
                "previous_status": "READY_FOR_VERIFICATION", "status": "INCOMPLETE",
                "reason_code": "MISSING_DOCUMENT_STAGE_EVIDENCE", "migration_version": "008_document_stage_records.sql",
            })
            self.assertEqual(apply_migrations(upgrade_url), [])
            self.assertEqual(packets.list_packet_events("legacy-tenant", packet_id), [
                {key: value for key, value in event.items() if key != "packet_id"} for event in events
            ])
            document_id = document_ids[0]
            document = next(row for row in packets.list_documents("legacy-tenant", packet_id) if row["packet_document_id"] == document_id)
            self.assertEqual(document["source_artifact"], artifact)
            self.assertEqual(document["original_pages"], [])
            self.assertEqual(document["provenance"], {"classification": "declared"})
            self.assertEqual(document["status"], "RECEIVED")
            self.assertEqual(packets.list_document_stages("legacy-tenant", packet_id, document_id), [])
        finally:
            pool.close()
        # Keep this schema with the acceptance database for migration inspection.

    def test_unknown_ambiguous_failed_and_incomplete_stages_never_accept(self):
        for stage in DocumentStage:
            for disposition in (StageDisposition.UNKNOWN, StageDisposition.AMBIGUOUS, StageDisposition.FAILED, StageDisposition.INCOMPLETE):
                with self.subTest(stage=stage, disposition=disposition):
                    packet_id = self._packet()
                    document_id, artifact = self._document(packet_id)
                    self._resolve(packet_id, document_id, "bill_of_lading")
                    run_id = self._run("bill_of_lading", artifact)
                    self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id)
                    self._complete(run_id)
                    kwargs = {"candidate_document_types": ("bill_of_lading", "commercial_invoice")} if stage == DocumentStage.CLASSIFICATION and disposition == StageDisposition.AMBIGUOUS else {}
                    self.packets.record_document_stage(self._stage(packet_id, document_id, stage, disposition, **kwargs))
                    document = self.packets.list_documents("stage-tenant", packet_id)[0]
                    expected = "FAILED" if disposition == StageDisposition.FAILED else f"{stage.value}_EXCEPTION"
                    self.assertEqual(document["status"], expected)
                    self.assertEqual(document["acceptance_state"], "NOT_EVALUATED")
                    self.assertEqual(self._evaluate(packet_id)["status"], "INCOMPLETE")

    def test_rollup_preserves_pipeline_order_for_all_stage_and_package_permutations(self):
        classification_status = {
            None: "RECEIVED", StageDisposition.UNKNOWN: "CLASSIFICATION_EXCEPTION",
            StageDisposition.AMBIGUOUS: "CLASSIFICATION_EXCEPTION", StageDisposition.INCOMPLETE: "CLASSIFICATION_EXCEPTION",
            StageDisposition.FAILED: "FAILED",
        }
        segmentation_status = {
            None: "RECEIVED", StageDisposition.UNKNOWN: "SEGMENTATION_EXCEPTION",
            StageDisposition.AMBIGUOUS: "SEGMENTATION_EXCEPTION", StageDisposition.INCOMPLETE: "SEGMENTATION_EXCEPTION",
            StageDisposition.FAILED: "FAILED",
        }
        package_status = {"PENDING": "PROCESSING", "FAILED": "FAILED", "BLOCKED_VERSION_SKEW": "FAILED", "COMPLETED": "COMPLETED"}
        for classification in (None, *StageDisposition):
            for segmentation in (None, *StageDisposition):
                for package in package_status:
                    with self.subTest(classification=classification, segmentation=segmentation, package=package):
                        packet_id = self._packet()
                        artifact = ArtifactRef(f"precedence/{uuid4().hex}", "e" * 64, "application/pdf", 20)
                        run_id = self._run("bill_of_lading", artifact)
                        self.packets.attach_document("stage-tenant", packet_id, run_id, original_pages=(2, 5), provenance={"source": "precedence-test"})
                        document_id = self.packets.list_documents("stage-tenant", packet_id)[0]["packet_document_id"]
                        if classification is not None:
                            kwargs = ({"document_type_id": "bill_of_lading"} if classification == StageDisposition.KNOWN else
                                      {"candidate_document_types": ("bill_of_lading", "commercial_invoice")} if classification == StageDisposition.AMBIGUOUS else {})
                            self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.CLASSIFICATION, classification, **kwargs))
                        if segmentation is not None:
                            kwargs = {"resolved_pages": (2, 5)} if segmentation == StageDisposition.KNOWN else {}
                            self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.SEGMENTATION, segmentation, **kwargs))
                        if package == "COMPLETED":
                            self._complete(run_id)
                        elif package != "PENDING":
                            lease = self.packages.acquire_execution_lease(run_id, "precedence-test", 60)
                            self.assertTrue(self.packages.append_fenced_event(
                                run_id, lease["fencing_token"], lease["generation"], "EXECUTION_FAILED",
                                {"error_code": package}, status=package,
                            ))
                        expected = (classification_status[classification] if classification != StageDisposition.KNOWN else
                                    segmentation_status[segmentation] if segmentation != StageDisposition.KNOWN else package_status[package])
                        document = self.packets.list_documents("stage-tenant", packet_id)[0]
                        self.assertEqual(document["status"], expected)
                        self.assertEqual(document["classification_disposition"], classification)
                        self.assertEqual(document["segmentation_disposition"], segmentation)
                        self.assertEqual(document["package_status"], package)
                        self.assertEqual(document["acceptance_state"], "AUTO_ACCEPTED" if expected == "COMPLETED" else "NOT_EVALUATED")
                        completeness = self._evaluate(packet_id)
                        self.assertEqual(completeness["status"], "INCOMPLETE")
                        self.assertEqual(completeness["document_runs"][0]["status"], expected)

    def test_stage_and_package_results_refresh_without_reattachment_and_revisions_fail_closed(self):
        packet_id, documents = self._complete_packet(complete=False)
        self.assertEqual(self._evaluate(packet_id)["status"], "INCOMPLETE")
        for _, _, run_id in documents:
            self._complete(run_id)
        self.assertEqual(self._evaluate(packet_id)["status"], "READY_FOR_VERIFICATION")
        self.assertTrue(all(row["status"] == "COMPLETED" for row in self.packets.list_documents("stage-tenant", packet_id)))
        document_id, artifact, _ = documents[0]
        self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.SEGMENTATION, StageDisposition.AMBIGUOUS))
        self.assertEqual(self.packets.get_packet("stage-tenant", packet_id)["status"], "INCOMPLETE")
        fresh = PacketRepository(self.pool)
        stages = fresh.list_document_stages("stage-tenant", packet_id, document_id)
        self.assertEqual([row["disposition"] for row in stages], ["KNOWN", "KNOWN", "AMBIGUOUS"])
        for stage in stages:
            self.assertEqual(stage["source_artifact"], asdict(artifact))
            self.assertEqual(stage["original_pages"], [2, 5])
            self.assertEqual(stage["provenance"], {"provider": "acceptance", "version": "1"})
        # Retrying an earlier successful observation cannot replace a newer exception.
        replay = self._stage(packet_id, document_id, DocumentStage.SEGMENTATION, resolved_pages=(2, 5))
        replay = replace(replay, idempotency_key=stages[1]["idempotency_key"])
        self.assertFalse(fresh.record_document_stage(replay).created)
        rows = fresh.list_documents("stage-tenant", packet_id)
        self.assertEqual(sum(row["status"] == "COMPLETED" for row in rows), 5)
        self.assertEqual(self._evaluate(packet_id)["status"], "INCOMPLETE")

    def test_completed_rejected_package_and_unrecorded_stages_do_not_make_ready(self):
        packet_id, _ = self._complete_packet(rejected=True)
        rows = self.packets.list_documents("stage-tenant", packet_id)
        self.assertEqual(sum(row["status"] == "FAILED" for row in rows), 1)
        self.assertEqual(self._evaluate(packet_id)["status"], "INCOMPLETE")
        packet_id = self._packet()
        document_id, artifact = self._document(packet_id)
        run_id = self._run("bill_of_lading", artifact)
        self._complete(run_id)
        self.assertEqual(self.packets.list_documents("stage-tenant", packet_id)[0]["status"], "RECEIVED")
        with self.assertRaises(ValueError):
            self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id)
        self._resolve(packet_id, document_id, "bill_of_lading")
        self.assertEqual(self.packets.list_documents("stage-tenant", packet_id)[0]["status"], "PROCESSING")

    def test_missing_unaccepted_and_failed_package_results_remain_unaccepted(self):
        for result in (None, "NOT_EVALUATED", "PENDING_REVIEW", "EXCEPTIONED", "FAILED", "BLOCKED_VERSION_SKEW"):
            with self.subTest(result=result):
                packet_id = self._packet()
                document_id, artifact = self._document(packet_id)
                self._resolve(packet_id, document_id, "bill_of_lading")
                run_id = self._run("bill_of_lading", artifact)
                self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id)
                if result is None:
                    # A status flag alone is insufficient: no durable result exists.
                    with self.pool.connection() as connection:
                        connection.execute("UPDATE package_runs SET status='COMPLETED' WHERE run_id=%s", (run_id,))
                elif result in {"FAILED", "BLOCKED_VERSION_SKEW"}:
                    lease = self.packages.acquire_execution_lease(run_id, "stage-acceptance", 60)
                    self.assertTrue(self.packages.append_fenced_event(
                        run_id, lease["fencing_token"], lease["generation"], "EXECUTION_FAILED",
                        {"error_code": result}, status=result,
                    ))
                else:
                    self._complete(run_id, result)
                document = self.packets.list_documents("stage-tenant", packet_id)[0]
                self.assertIn(document["status"], {"PROCESSING", "FAILED"})
                self.assertEqual(document["acceptance_state"], "NOT_EVALUATED")
                self.assertEqual(self._evaluate(packet_id)["status"], "INCOMPLETE")

    def test_concurrent_replays_conflicts_and_database_immutability(self):
        packet_id = self._packet()
        document_id, artifact = self._document(packet_id)
        submission = self._stage(packet_id, document_id, DocumentStage.CLASSIFICATION, document_type_id="bill_of_lading")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: self.packets.record_document_stage(submission), range(2)))
        self.assertEqual(sum(result.created for result in results), 1)
        self.assertEqual(len({result.stage_record_id for result in results}), 1)
        with self.assertRaises(IdempotencyConflict):
            self.packets.record_document_stage(replace(submission, provenance={"different": True}))
        stages = self.packets.list_document_stages("stage-tenant", packet_id, document_id)
        self.assertEqual(len(stages), 1)
        with self.assertRaisesRegex(psycopg.Error, "stage source/page snapshot does not match"):
            with self.pool.connection() as connection, connection.transaction():
                connection.execute(
                    """INSERT INTO document_stage_records(stage_record_id,packet_document_id,idempotency_key,request_digest,
                       stage,disposition,source_artifact,original_pages,document_type_id,provenance)
                       VALUES (%s,%s,%s,%s,'CLASSIFICATION','KNOWN','{}'::jsonb,ARRAY[2,5],'bill_of_lading','{\"source\":\"tampered\"}'::jsonb)""",
                    (uuid4(), document_id, uuid4().hex, uuid4().hex),
                )
        for statement, params in [
            ("UPDATE document_stage_records SET disposition='UNKNOWN' WHERE stage_record_id=%s", (results[0].stage_record_id,)),
            ("DELETE FROM document_stage_records WHERE stage_record_id=%s", (results[0].stage_record_id,)),
            ("UPDATE packet_documents SET original_pages=ARRAY[1] WHERE packet_document_id=%s", (document_id,)),
            ("UPDATE packet_documents SET source_artifact='{}'::jsonb WHERE packet_document_id=%s", (document_id,)),
            ("DELETE FROM packet_documents WHERE packet_document_id=%s", (document_id,)),
        ]:
            expected_error = "append-only" if "document_stage_records" in statement else "packet document identity is immutable"
            with self.subTest(statement=statement), self.assertRaisesRegex(psycopg.Error, expected_error):
                with self.pool.connection() as connection, connection.transaction():
                    connection.execute(statement, params)
        self.assertEqual(self.packets.list_document_stages("stage-tenant", packet_id, document_id)[0]["source_artifact"], asdict(artifact))
        for operation in (
            lambda: self.packets.list_document_stages("other-tenant", packet_id, document_id),
            lambda: self.packets.record_document_stage(replace(submission, tenant_id="other-tenant", idempotency_key=uuid4().hex)),
            lambda: self.packets.list_documents("other-tenant", packet_id),
        ):
            with self.assertRaises(PackageNotFound):
                operation()

    def test_mismatched_pages_sources_and_types_are_rejected(self):
        packet_id = self._packet()
        document_id, artifact = self._document(packet_id)
        for pages in ((1, 2), (), (5, 2), (2, 2), (True, 5), (2_147_483_648,)):
            with self.subTest(pages=pages), self.assertRaises(ValueError):
                self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.SEGMENTATION, resolved_pages=pages))
        self._resolve(packet_id, document_id, "bill_of_lading")
        for document_type, source in (("commercial_invoice", artifact), ("bill_of_lading", replace(artifact, sha256="b" * 64))):
            run_id = self._run(document_type, source)
            with self.assertRaises(ValueError):
                self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id)
        run_id = self._run("bill_of_lading", artifact)
        self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id)
        self.assertFalse(self.packets.link_document_run("stage-tenant", packet_id, document_id, run_id))
        with self.assertRaises(ValueError):
            self.packets.record_document_stage(self._stage(packet_id, document_id, DocumentStage.CLASSIFICATION, document_type_id="commercial_invoice"))

    def test_http_pages_enforce_postgresql_integer_bounds_before_writing(self):
        packet_id = self._packet()
        url = f"/v1/packets/{packet_id}/documents"
        body = {"source_artifact": asdict(ArtifactRef(f"page-bounds/{uuid4().hex}", "f" * 64, "application/pdf", 20)),
                "original_pages": [1, 2_147_483_647], "provenance": {"source": "page-bounds-test"}}
        headers = self._api_headers()
        with patch.dict(os.environ, self._api_environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    for page in (0, -1, 2_147_483_648, 10**100, True, 1.5, "2"):
                        with self.subTest(input="original_pages", page=page):
                            response = client.post(url, json={**body, "original_pages": [page]}, headers=headers)
                            self.assertEqual(response.status_code, 422, response.text)
                    self.assertEqual(client.get(url, headers=headers).json(), [])
                    response = client.post(url, json=body, headers=headers)
                    self.assertEqual(response.status_code, 202, response.text)
                    document_id = response.json()["packet_document_id"]
                    stage_url = f"{url}/{document_id}/stages"
                    stage_body = {"disposition": "KNOWN", "resolved_pages": [1, 2_147_483_647], "provenance": {"source": "page-bounds-test"}}
                    for page in (0, -1, 2_147_483_648, 10**100, True, 1.5, "2"):
                        with self.subTest(input="resolved_pages", page=page):
                            response = client.post(stage_url + "/SEGMENTATION", json={**stage_body, "resolved_pages": [page]}, headers=headers)
                            self.assertEqual(response.status_code, 422, response.text)
                    self.assertEqual(client.get(stage_url, headers=headers).json(), [])
                    response = client.post(stage_url + "/SEGMENTATION", json=stage_body, headers=headers)
                    self.assertEqual(response.status_code, 202, response.text)
                    self.assertEqual(client.get(stage_url, headers=headers).json()[0]["resolved_pages"], [1, 2_147_483_647])
                    self.assertEqual(client.get(url, headers=headers).json()[0]["original_pages"], [1, 2_147_483_647])
            finally:
                get_settings.cache_clear()
        # Direct repository intake follows the same bound without reaching SQL.
        with self.assertRaisesRegex(ValueError, "2147483647"):
            self._document(packet_id, pages=(2_147_483_648,))

    def test_http_packet_stage_flow_validation_replay_conflict_and_tenant_isolation(self):
        with patch.dict(os.environ, self._api_environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    headers = self._api_headers()
                    body = {"sector_id": "trade_finance", "packet_type_id": "letter_of_credit", "packet_version": "v1"}
                    response = client.post("/v1/packets", json=body, headers=headers)
                    self.assertEqual(response.status_code, 202, response.text)
                    packet_id = UUID(response.json()["packet_id"])
                    self.assertEqual(client.post("/v1/packets", json=body, headers=headers).status_code, 200)
                    artifact = ArtifactRef(f"acceptance/{uuid4().hex}", "c" * 64, "application/pdf", 50)
                    document_body = {"source_artifact": asdict(artifact), "original_pages": [2, 5], "provenance": {"origin": "synthetic"}}
                    url = f"/v1/packets/{packet_id}/documents"
                    response = client.post(url, json=document_body, headers=headers)
                    self.assertEqual(response.status_code, 202, response.text)
                    document_id = response.json()["packet_document_id"]
                    self.assertEqual(client.post(url, json=document_body, headers=headers).status_code, 200)
                    self.assertEqual(client.post(url, json={**document_body, "original_pages": [1]}, headers=headers).status_code, 409)
                    self.assertEqual(client.post(url, json={**document_body, "status": "COMPLETED"}, headers=headers).status_code, 422)
                    self.assertEqual(client.post(url, json={**document_body, "original_pages": [True]}, headers=headers).status_code, 422)
                    stage_url = f"{url}/{document_id}/stages"
                    classification = {"disposition": "KNOWN", "document_type_id": "bill_of_lading", "provenance": {"provider": "declared"}}
                    self.assertEqual(client.post(stage_url + "/CLASSIFICATION", json=classification, headers=headers).status_code, 202)
                    self.assertEqual(client.post(stage_url + "/CLASSIFICATION", json=classification, headers=headers).status_code, 200)
                    self.assertEqual(client.post(stage_url + "/CLASSIFICATION", json={**classification, "document_type_id": "commercial_invoice"}, headers=headers).status_code, 409)
                    segment_headers = {**headers, "Idempotency-Key": uuid4().hex}
                    segmentation = {"disposition": "KNOWN", "resolved_pages": [1], "provenance": {"provider": "declared"}}
                    self.assertEqual(client.post(stage_url + "/SEGMENTATION", json=segmentation, headers=segment_headers).status_code, 400)
                    self.assertEqual(client.post(stage_url + "/SEGMENTATION", json={**segmentation, "resolved_pages": [2, 5]}, headers=segment_headers).status_code, 202)
                    run_id = self._run("bill_of_lading", artifact)
                    self.assertEqual(client.post(f"{url}/{document_id}/run", json={"run_id": str(run_id)}, headers=headers).status_code, 200)
                    self._complete(run_id)
                    documents = client.get(url, headers=headers).json()
                    self.assertEqual(documents[0]["status"], "COMPLETED")
                    self.assertEqual(documents[0]["original_pages"], [2, 5])
                    packet = client.get(f"/v1/packets/{packet_id}", headers=headers).json()
                    self.assertEqual(packet["status"], "INCOMPLETE")
                    self.assertEqual(len(packet["completeness"]["missing_document_types"]), 5)
                    self.assertEqual(len(client.get(stage_url, headers=headers).json()), 2)
                    self.assertGreater(len(client.get(f"/v1/packets/{packet_id}/events", headers=headers).json()), 3)
                    # A forged tenant header cannot alter the signed principal's scope.
                    self.assertEqual(client.get(stage_url, headers=self._api_headers(x_tenant="other-tenant")).status_code, 200)
                    self.assertEqual(client.get(f"/v1/packets/{packet_id}", headers=self._api_headers(x_tenant="other-tenant")).status_code, 200)
                    self.assertEqual(client.get(stage_url, headers=self._api_headers(tenant="other-tenant")).status_code, 404)
            finally:
                get_settings.cache_clear()

    def test_http_candidate_drafts_are_source_bound_and_tenant_scoped(self):
        artifact = ArtifactRef(f"candidate/{uuid4().hex}", "d" * 64, "application/pdf", 10)
        run_id = self._run("bill_of_lading", artifact)
        evidence = {
            "event_kind": "CORRECTION", "document_id": "candidate-doc", "field_id": "carrier",
            "element_type": "Text", "original_value": "old", "corrected_value": "new",
            "value_kind": "SOURCE_TRUTH", "reason_code": "OCR", "exception_trigger": "review",
            "source_page": 1, "reviewer_id": "acceptance-reviewer",
            "reviewed_at": datetime.now(UTC).isoformat(), "adjudication_status": "GOLD",
            "consent_state": "TENANT_TRAINING_ALLOWED",
            "permission_scope": {"candidate_generation": True}, "provenance": {"source": "acceptance"},
        }
        with patch.dict(os.environ, self._api_environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    headers = self._api_headers()
                    self.assertEqual(client.get("/v1/learning-candidates").status_code, 401)
                    self.assertEqual(client.get(
                        "/v1/learning-candidates", headers=self._api_headers(roles=("viewer",)),
                    ).status_code, 403)
                    baseline = len(client.get("/v1/learning-candidates", headers=headers).json())
                    captured = client.post(f"/v1/packages/{run_id}/learning-evidence", json=evidence, headers=headers)
                    self.assertEqual(captured.status_code, 202, captured.text)
                    body = {"evidence_id": captured.json()["evidence_id"], "candidate_kind": "TYPE_ELEMENT_CELL",
                            "element_kind": "Text", "document_type_id": "bill_of_lading",
                            "proposal": {"change": "guidance"}, "provenance": {"source": "acceptance"}}
                    candidate_headers = self._api_headers()
                    created = client.post("/v1/learning-candidates", json=body, headers=candidate_headers)
                    self.assertEqual(created.status_code, 202, created.text)
                    self.assertEqual(created.json()["status"], "DRAFT")
                    self.assertEqual(client.post("/v1/learning-candidates", json=body, headers=candidate_headers).status_code, 200)
                    self.assertEqual(client.post("/v1/learning-candidates", json={**body, "document_type_id": "certificate_of_insurance"}, headers={**candidate_headers, "Idempotency-Key": uuid4().hex}).status_code, 422)
                    self.assertEqual(len(client.get("/v1/learning-candidates", headers=headers).json()), baseline + 1)
                    self.assertEqual(client.get("/v1/learning-candidates", headers=self._api_headers(tenant="other-tenant")).json(), [])
            finally:
                get_settings.cache_clear()

    def test_http_field_review_uses_signed_identity_and_never_mutates_runtime(self):
        artifact = ArtifactRef(f"field-review/{uuid4().hex}", "a" * 64, "application/pdf", 10)
        run_id = self._run("bill_of_lading", artifact)
        occurrence = {
            "document_id": "field-review-doc", "field_id": "carrier", "element_type": "Text",
            "original_value": "Original Carrier",
            "evidence_regions": [{"page": 1, "bbox": [1, 2, 3, 4], "quote": "Original Carrier"}],
            "provenance": {"parser_artifact_sha256": "a" * 64},
        }
        with patch.dict(os.environ, self._api_environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    headers = self._api_headers()
                    url = f"/v1/packages/{run_id}/field-occurrences"
                    created = client.post(url, json=occurrence, headers=headers)
                    self.assertEqual(created.status_code, 202, created.text)
                    occurrence_id = created.json()["occurrence_id"]
                    self.assertEqual(client.post(url, json=occurrence, headers=headers).status_code, 200)
                    decision = {
                        "action": "CORRECT", "corrected_value": "Corrected Carrier", "reason_code": "OCR",
                        "decided_at": datetime.now(UTC).isoformat(),
                    }
                    made = client.post(f"/v1/field-occurrences/{occurrence_id}/decisions", json=decision, headers=headers)
                    self.assertEqual(made.status_code, 202, made.text)
                    decision_id = made.json()["field_decision_id"]
                    adjudication = {"status": "GOLD", "rationale_code": "second_review", "adjudicated_at": datetime.now(UTC).isoformat()}
                    self.assertEqual(client.post(f"/v1/field-decisions/{decision_id}/adjudications", json=adjudication, headers=headers).status_code, 202)
                    self.assertEqual(client.get(f"/review/packages/{run_id}", headers=headers).status_code, 200)
                    self.assertEqual(client.post(f"/v1/field-decisions/{decision_id}/adjudications", json=adjudication, headers=self._api_headers(roles=("reviewer",))).status_code, 403)
            finally:
                get_settings.cache_clear()

"""M0 acceptance checks for the durable execution boundary.

These are deliberately database-backed tests.  They must only run against a
throwaway database whose name starts with ``idp_acceptance_``; see
``scripts/run_m0_acceptance.py`` for the provisioned local entry point.
"""

from __future__ import annotations

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import UTC, datetime
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from typing import TypedDict
from urllib.parse import urlparse
from uuid import uuid4

from langgraph.graph import START, StateGraph

from idp_platform.config import Settings
from idp_platform.contracts.base import ExecutionContext
from idp_platform.contracts.learning import (
    AdjudicationStatus, CandidateKind, CandidateSubmission, ConsentState,
    LabelReasonCode, LabelValueKind, LearningEvidenceKind, LearningEvidenceSubmission,
)
from idp_platform.contracts.packet import PacketSubmission
from idp_platform.contracts.review import ReviewAction, ReviewDecisionSubmission
from idp_platform.contracts.field_review import (
    FieldAdjudicationStatus, FieldAdjudicationSubmission, FieldOccurrenceSubmission,
    FieldReviewAction, FieldReviewSubmission,
)
from idp_platform.domains.registry import (
    domain_pack_path,
    resolve_domain_binding,
    resolve_element_snapshot_refs,
    resolve_packet_manifest,
    resolve_retry_policy,
    resolve_routing_profile,
    resolve_type_snapshot,
)
from idp_platform.runtime.checkpointer import LeaseLost, open_checkpointer
from idp_platform.runtime.graph_registry import current_graph_build
from idp_platform.runtime.worker import LocalWorker
from idp_platform.storage.artifact_store import LocalFilesystemArtifactStore
from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.execution_repository import ExecutionRepository, PackageSubmission
from idp_platform.storage.execution_repository import CandidateIneligible, IdempotencyConflict, PackageNotFound
from idp_platform.storage.packet_repository import PacketRepository
from idp_platform.storage.field_review_repository import FieldReviewRepository
from idp_platform.storage.dataset_repository import DatasetRepository
from idp_platform.contracts.datasets import DatasetSubmission, LabelSubmission


def _database_name(url: str) -> str:
    """Return the database component without accepting an ambiguous URL."""
    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"} or not parsed.path:
        raise RuntimeError("IDP_ACCEPTANCE_DATABASE_URL must be a PostgreSQL database URL")
    return parsed.path.lstrip("/").split("/", maxsplit=1)[0]


def _acceptance_database_url() -> str:
    url = os.environ.get("IDP_ACCEPTANCE_DATABASE_URL", "")
    if not url:
        raise RuntimeError(
            "IDP_ACCEPTANCE_DATABASE_URL is required. Use scripts/run_m0_acceptance.py "
            "to provision an isolated database."
        )
    name = _database_name(url)
    if not name.startswith("idp_acceptance_"):
        raise RuntimeError(
            "Acceptance tests refuse to run unless the database name starts with "
            "'idp_acceptance_'."
        )
    return url


class _CounterState(TypedDict):
    counter: int


def _counter_graph(checkpointer):
    graph = StateGraph(_CounterState)
    graph.add_node("increment", lambda state: {"counter": state.get("counter", 0) + 1})
    graph.add_edge(START, "increment")
    return graph.compile(checkpointer=checkpointer)


class _CrashAfterCheckpointWorker(LocalWorker):
    """Terminate the process after the graph checkpoint, before terminal publication."""

    def _execute_graph(self, *args, **kwargs):
        super()._execute_graph(*args, **kwargs)
        os._exit(47)


_CRASH_LEASE_SECONDS = 5


def _run_crashing_worker(database_url: str, artifact_root: str) -> None:
    """Separate-process target used to prove recovery from an abrupt worker death."""
    settings = Settings(database_url=database_url, artifact_root=Path(artifact_root))
    _CrashAfterCheckpointWorker(
        settings,
        owner_id="acceptance-crash-worker",
        # Short enough to expire quickly, long enough that a cold spawned
        # process (slow import/connection on Windows) cannot lose it mid-claim.
        execution_lease_seconds=_CRASH_LEASE_SECONDS,
        outbox_lease_seconds=_CRASH_LEASE_SECONDS,
        heartbeat_interval_seconds=60,
    ).run_once()


class M0DurabilityAcceptanceTests(unittest.TestCase):
    """Acceptance scenarios for idempotency, leases, retries, review, and checkpoints."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.database_url = _acceptance_database_url()
        apply_migrations(cls.database_url)
        cls.pool = create_pool(cls.database_url)
        cls.repository = ExecutionRepository(cls.pool)
        cls.field_reviews = FieldReviewRepository(cls.pool)
        cls.datasets = DatasetRepository(cls.pool)
        cls.artifact_directory = TemporaryDirectory(prefix="idp-m0-acceptance-")
        cls.settings = Settings(
            database_url=cls.database_url,
            artifact_root=Path(cls.artifact_directory.name),
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.pool.close()
        cls.artifact_directory.cleanup()

    def _submission(self, *, idempotency_key: str | None = None) -> PackageSubmission:
        nonce = uuid4().hex
        return PackageSubmission(
            tenant_id="acceptance-tenant",
            idempotency_key=idempotency_key or f"package-{nonce}",
            request_digest=f"request-{nonce}",
            source_artifact={"artifact_id": f"source-{nonce}", "sha256": nonce},
            sector_id="trade_finance",
            document_type_id="bill_of_lading",
            type_version="v1",
            type_digest=f"snapshot-{nonce}",
            execution_context={"test_run": nonce},
        )

    def _lease(self, run_id):
        lease = self.repository.acquire_execution_lease(run_id, "acceptance-worker", lease_seconds=60)
        self.assertIsNotNone(lease)
        return lease

    def _worker_submission(
        self,
        sector_id: str,
        document_type_id: str,
        type_version: str = "v1",
    ) -> PackageSubmission:
        """Create a fully pinned package with the registered synthetic parse artifact."""
        binding = resolve_domain_binding(sector_id, document_type_id, type_version)
        snapshot = resolve_type_snapshot(sector_id, document_type_id, type_version)
        retry_policy = resolve_retry_policy(binding)
        from idp_platform.runtime.routing_overlay import overlay_live_model_routing

        routing_profile = overlay_live_model_routing(
            resolve_routing_profile(binding), document_type_id, self.settings
        )
        element_skill_snapshots, element_cell_snapshots = resolve_element_snapshot_refs(binding)
        from idp_platform.runtime.prompt_assembly import prompt_set_sha256
        from idp_platform.storage.hint_repository import EMPTY_HINT_CATALOG_SHA256
        pack = domain_pack_path(sector_id, document_type_id, type_version)
        artifact = LocalFilesystemArtifactStore(self.settings.artifact_root).put(
            f"acceptance-inputs/{uuid4().hex}.json",
            (pack / binding.fixture_filename).read_bytes(),
            "application/vnd.idp.parse+json",
        )
        graph_build = current_graph_build()
        context = asdict(
            ExecutionContext(
                context_id=str(uuid4()),
                graph_version=graph_build.graph_version,
                graph_artifact_digest=graph_build.graph_artifact_digest,
                langgraph_version=graph_build.langgraph_version,
                state_schema_version=graph_build.state_schema_version,
                type_snapshot=snapshot,
                rules_version=binding.rules_version,
                model_registry_version=binding.model_registry_version,
                prompt_builder_version=binding.prompt_builder_version,
                retry_policy=retry_policy,
                element_contract=binding.element_contract,
                routing_profile=asdict(routing_profile),
                element_skill_snapshots=element_skill_snapshots,
                element_cell_snapshots=element_cell_snapshots,
                prompt_set_sha256=prompt_set_sha256(binding),
                hint_set_sha256=EMPTY_HINT_CATALOG_SHA256,
            )
        )
        return PackageSubmission(
            tenant_id="acceptance-tenant",
            idempotency_key=f"worker-package-{uuid4().hex}",
            request_digest=f"worker-request-{uuid4().hex}",
            source_artifact=asdict(artifact),
            sector_id=sector_id,
            document_type_id=document_type_id,
            type_version=type_version,
            type_digest=snapshot.digest,
            execution_context=context,
            graph_version=graph_build.graph_version,
            state_schema_version=graph_build.state_schema_version,
        )

    def test_duplicate_intake_is_idempotent_and_conflicts_are_rejected(self) -> None:
        submission = self._submission(idempotency_key=f"duplicate-{uuid4().hex}")
        created = self.repository.submit_package(submission)
        replay = self.repository.submit_package(submission)

        self.assertTrue(created.created)
        self.assertFalse(replay.created)
        self.assertEqual(created.run_id, replay.run_id)

        with self.assertRaisesRegex(ValueError, "Idempotency key"):
            self.repository.submit_package(replace(submission, request_digest="different-request"))

    def test_stale_worker_is_fenced_after_lease_takeover(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        first = self._lease(run_id)
        self.assertTrue(
            self.repository.append_fenced_event(
                run_id, first["fencing_token"], first["generation"], "FIRST_WRITE", {"worker": 1}
            )
        )
        self.assertTrue(
            self.repository.release_execution_lease(
                run_id, first["fencing_token"], first["generation"]
            )
        )
        second = self._lease(run_id)
        self.assertGreater(second["generation"], first["generation"])
        self.assertFalse(
            self.repository.append_fenced_event(
                run_id, first["fencing_token"], first["generation"], "STALE_WRITE", {"worker": 1}
            )
        )
        self.assertTrue(
            self.repository.append_fenced_event(
                run_id, second["fencing_token"], second["generation"], "CURRENT_WRITE", {"worker": 2}
            )
        )
        event_types = [event["event_type"] for event in self.repository.list_events("acceptance-tenant", run_id) or []]
        self.assertNotIn("STALE_WRITE", event_types)
        self.assertIn("CURRENT_WRITE", event_types)

    def test_concurrent_workers_have_exactly_one_lease_owner(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id

        def acquire(owner_id: str):
            return self.repository.acquire_execution_lease(run_id, owner_id, lease_seconds=60)

        with ThreadPoolExecutor(max_workers=2) as executor:
            leases = list(executor.map(acquire, ("acceptance-worker-a", "acceptance-worker-b")))
        winners = [lease for lease in leases if lease is not None]
        self.assertEqual(len(winners), 1)
        self.assertIn(winners[0]["owner_id"], {"acceptance-worker-a", "acceptance-worker-b"})

    def test_attempt_completion_replays_the_persisted_result(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        lease = self._lease(run_id)
        first = self.repository.reserve_execution_attempt(
            run_id, lease["fencing_token"], lease["generation"], "extract:shipper", "digest-1"
        )
        result = {"value": "Example Exporter", "confidence": 0.99}
        self.assertIsNone(first.completed_result)
        self.assertEqual(
            self.repository.complete_execution_attempt(
                run_id, lease["fencing_token"], lease["generation"], first.attempt_id, "digest-1", result
            ),
            result,
        )
        replay = self.repository.reserve_execution_attempt(
            run_id, lease["fencing_token"], lease["generation"], "extract:shipper", "digest-1"
        )
        self.assertEqual(replay.attempt_id, first.attempt_id)
        self.assertEqual(replay.completed_result, result)

    def test_concurrent_review_replay_is_idempotent_and_enqueues_one_resume(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        lease = self._lease(run_id)
        case_id = self.repository.prepare_review_case(
            run_id, lease["fencing_token"], lease["generation"], ["shipper"]
        )
        self.assertTrue(self.repository.mark_execution_parked(run_id, lease["fencing_token"], lease["generation"]))
        decision = ReviewDecisionSubmission(
            tenant_id="acceptance-tenant",
            run_id=run_id,
            decision_id=uuid4(),
            request_digest="review-decision-digest",
            action=ReviewAction.ACCEPT_EXCEPTIONS,
            reviewer_id="acceptance-reviewer",
            decided_at=datetime.now(UTC).isoformat(),
            rationale_code="acceptance-test",
        )
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda _index: self.repository.record_review_decision(decision), range(2)))
        self.assertEqual({outcome.review_case_id for outcome in outcomes}, {case_id})
        self.assertEqual(sum(outcome.created for outcome in outcomes), 1)
        with self.pool.connection() as connection:
            resume_count = connection.execute(
                "SELECT count(*) AS count FROM outbox_events "
                "WHERE aggregate_id=%s AND event_type='PACKAGE_RESUME_REQUESTED'",
                (run_id,),
            ).fetchone()["count"]
        self.assertEqual(resume_count, 1)

    def test_checkpoint_writes_are_fenced_to_the_current_lease(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        lease = self._lease(run_id)
        config = {"configurable": {"thread_id": str(run_id)}}
        with open_checkpointer(
            self.database_url,
            run_id=run_id,
            token=lease["fencing_token"],
            generation=lease["generation"],
        ) as saver:
            graph = _counter_graph(saver)
            result = graph.invoke({"counter": 0}, config)
            self.assertEqual(result["counter"], 1)

        self.assertTrue(self.repository.release_execution_lease(run_id, lease["fencing_token"], lease["generation"]))
        with open_checkpointer(
            self.database_url,
            run_id=run_id,
            token=lease["fencing_token"],
            generation=lease["generation"],
        ) as saver:
            with self.assertRaises(LeaseLost):
                _counter_graph(saver).invoke({"counter": 1}, config)

    def test_aa_worker_parks_then_resumes_the_same_bill_of_lading_thread(self) -> None:
        run_id = self.repository.submit_package(
            self._worker_submission("trade_finance", "bill_of_lading")
        ).run_id
        worker = LocalWorker(self.settings, owner_id="acceptance-review-worker")
        self.assertTrue(worker.run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "WAITING_REVIEW")

        decision = ReviewDecisionSubmission(
            tenant_id="acceptance-tenant",
            run_id=run_id,
            decision_id=uuid4(),
            request_digest=f"resume-{uuid4().hex}",
            action=ReviewAction.ACCEPT_EXCEPTIONS,
            reviewer_id="acceptance-reviewer",
            decided_at=datetime.now(UTC).isoformat(),
            rationale_code="acceptance-test",
        )
        self.assertTrue(self.repository.record_review_decision(decision).created)
        self.assertTrue(worker.run_once())
        package = self.repository.get_package_by_id(run_id)
        self.assertEqual(package["status"], "COMPLETED")
        event_types = [event["event_type"] for event in self.repository.list_events("acceptance-tenant", run_id) or []]
        self.assertIn("EXECUTION_PARKED", event_types)
        self.assertIn("REVIEW_DECISION_APPLIED", event_types)
        self.assertIn("EXECUTION_COMPLETED", event_types)

    def test_worker_fails_closed_when_an_element_cell_pin_is_tampered(self) -> None:
        submission = self._worker_submission("insurance", "certificate_of_insurance")
        context = dict(submission.execution_context)
        pins = [dict(item) for item in context["element_cell_snapshots"]]
        pins[0]["digest"] = "0" * 64
        context["element_cell_snapshots"] = pins
        run_id = self.repository.submit_package(
            replace(submission, execution_context=context)
        ).run_id

        # This test exercises a specific outbox event.  Earlier durability
        # cases deliberately retain independent events for forensic inspection;
        # mark only those unrelated test events published before polling.
        with self.pool.connection() as connection:
            connection.execute(
                "UPDATE outbox_events SET published_at=now() "
                "WHERE aggregate_id<>%s AND published_at IS NULL",
                (run_id,),
            )
        worker = LocalWorker(self.settings, owner_id="acceptance-element-pin-worker")
        self.assertTrue(worker.run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "FAILED")
        failures = [
            event for event in self.repository.list_events("acceptance-tenant", run_id) or []
            if event["event_type"] == "EXECUTION_FAILED"
        ]
        self.assertEqual(failures[-1]["payload"]["error_code"], "UnsupportedInput")

    def test_worker_completes_registered_commercial_invoice_fixture(self) -> None:
        run_id = self.repository.submit_package(
            self._worker_submission("trade_finance", "commercial_invoice")
        ).run_id
        with self.pool.connection() as connection:
            connection.execute(
                "UPDATE outbox_events SET published_at=now() "
                "WHERE aggregate_id<>%s AND published_at IS NULL",
                (run_id,),
            )
        worker = LocalWorker(self.settings, owner_id="acceptance-invoice-worker")
        self.assertTrue(worker.run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "COMPLETED")

    def test_worker_completes_registered_packing_list_fixture(self) -> None:
        run_id = self.repository.submit_package(self._worker_submission("trade_finance", "packing_list")).run_id
        with self.pool.connection() as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE aggregate_id<>%s AND published_at IS NULL", (run_id,))
        self.assertTrue(LocalWorker(self.settings, owner_id="acceptance-packing-worker").run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "COMPLETED")

    def test_worker_completes_registered_insurance_document_fixture(self) -> None:
        run_id = self.repository.submit_package(self._worker_submission("trade_finance", "insurance_document")).run_id
        with self.pool.connection() as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE aggregate_id<>%s AND published_at IS NULL", (run_id,))
        self.assertTrue(LocalWorker(self.settings, owner_id="acceptance-insurance-document-worker").run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "COMPLETED")

    def test_worker_completes_registered_certificate_of_origin_fixture(self) -> None:
        run_id = self.repository.submit_package(self._worker_submission("trade_finance", "certificate_of_origin")).run_id
        with self.pool.connection() as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE aggregate_id<>%s AND published_at IS NULL", (run_id,))
        self.assertTrue(LocalWorker(self.settings, owner_id="acceptance-certificate-origin-worker").run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "COMPLETED")

    def test_candidate_is_bound_to_gold_evidence_source_type_and_is_append_only(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        evidence = self.repository.capture_learning_evidence(LearningEvidenceSubmission(
            tenant_id="acceptance-tenant", run_id=run_id, idempotency_key=f"evidence-{uuid4().hex}",
            request_digest="candidate-evidence", event_kind=LearningEvidenceKind.CORRECTION,
            document_id="doc-1", field_id="carrier", element_type="Text", layout_family=None,
            source_family=None, original_value="old", corrected_value="new",
            value_kind=LabelValueKind.SOURCE_TRUTH, reason_code=LabelReasonCode.OCR,
            exception_trigger="review", source_page=1, evidence_regions=[], crop_artifact=None,
            reviewer_id="reviewer", reviewed_at=datetime.now(UTC).isoformat(),
            adjudication_status=AdjudicationStatus.GOLD,
            consent_state=ConsentState.TENANT_TRAINING_ALLOWED,
            permission_scope={"candidate_generation": True}, provenance={"source": "acceptance"},
        ))
        candidate = CandidateSubmission(
            tenant_id="acceptance-tenant", evidence_id=evidence.evidence_id,
            idempotency_key=f"candidate-source-bound-{uuid4().hex}", request_digest="candidate-request",
            candidate_kind=CandidateKind.TYPE_ELEMENT_CELL, element_kind="Text",
            document_type_id="bill_of_lading", proposal={"change": "label guidance"},
            provenance={"author": "acceptance"},
        )
        created = self.repository.create_learning_candidate(candidate)
        self.assertTrue(created.created)
        self.assertEqual(created.status.value, "DRAFT")
        self.assertFalse(self.repository.create_learning_candidate(candidate).created)
        with self.assertRaisesRegex(CandidateIneligible, "does not match source evidence"):
            self.repository.create_learning_candidate(replace(candidate, idempotency_key=f"candidate-cross-type-{uuid4().hex}", document_type_id="certificate_of_insurance"))
        with self.assertRaises(IdempotencyConflict):
            self.repository.create_learning_candidate(replace(
                candidate, proposal={"change": "different"}, request_digest="candidate-request-different"
            ))
        with self.pool.connection() as connection:
            with self.assertRaisesRegex(Exception, "append-only"):
                connection.execute("UPDATE learning_candidate_snapshots SET status='DRAFT' WHERE candidate_id=%s", (created.candidate_id,))

    def test_field_review_is_evidence_addressed_append_only_and_non_serving(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        occurrence = FieldOccurrenceSubmission(
            tenant_id="acceptance-tenant", run_id=run_id, idempotency_key=f"field-occurrence-{uuid4().hex}",
            request_digest="field-occurrence-v1", document_id="source-doc", field_id="carrier",
            element_type="Text", original_value="Original Carrier",
            evidence_regions=[{"page": 1, "bbox": [1, 2, 3, 4], "quote": "Original Carrier"}],
            provenance={"parser_artifact_sha256": "a" * 64},
        )
        registered = self.field_reviews.register_occurrence(occurrence)
        self.assertTrue(registered.created)
        self.assertFalse(self.field_reviews.register_occurrence(occurrence).created)
        decision = FieldReviewSubmission(
            tenant_id="acceptance-tenant", occurrence_id=registered.record_id, idempotency_key=f"field-decision-{uuid4().hex}",
            request_digest="field-decision-v1", action=FieldReviewAction.CORRECT,
            corrected_value="Corrected Carrier", reason_code="OCR", reviewer_id="signed-reviewer",
            decided_at=datetime.now(UTC),
        )
        decided = self.field_reviews.record_decision(decision)
        self.assertTrue(decided.created)
        adjudicated = self.field_reviews.adjudicate(FieldAdjudicationSubmission(
            tenant_id="acceptance-tenant", field_decision_id=decided.record_id, idempotency_key=f"field-adjudication-{uuid4().hex}",
            request_digest="field-adjudication-v1", status=FieldAdjudicationStatus.GOLD,
            adjudicator_id="signed-admin", rationale_code="second_review", adjudicated_at=datetime.now(UTC),
        ))
        self.assertTrue(adjudicated.created)
        self.assertEqual(self.repository.get_package_by_id(run_id)["execution_context"], {"test_run": self.repository.get_package_by_id(run_id)["execution_context"]["test_run"]})
        self.assertEqual(len(self.field_reviews.list_occurrences("acceptance-tenant", run_id)), 1)
        self.assertEqual(self.field_reviews.list_occurrences("other-tenant", run_id), [])
        with self.pool.connection() as connection, self.assertRaisesRegex(Exception, "append-only"):
            connection.execute("UPDATE field_review_decisions SET reason_code='tampered' WHERE field_decision_id=%s", (decided.record_id,))

    def test_adjudicated_labels_and_datasets_are_lineage_linked_and_append_only(self) -> None:
        run_id = self.repository.submit_package(self._submission()).run_id
        occurrence = self.field_reviews.register_occurrence(FieldOccurrenceSubmission(
            tenant_id="acceptance-tenant", run_id=run_id, idempotency_key=f"dataset-occurrence-{uuid4().hex}", request_digest="occ-v1",
            document_id="dataset-doc", field_id="carrier", element_type="Text", original_value="old",
            evidence_regions=[{"page": 1, "bbox": [1, 2, 3, 4], "quote": "old"}], provenance={"source": "acceptance"},
        ))
        decision = self.field_reviews.record_decision(FieldReviewSubmission(
            tenant_id="acceptance-tenant", occurrence_id=occurrence.record_id, idempotency_key=f"dataset-decision-{uuid4().hex}", request_digest="decision-v1",
            action=FieldReviewAction.CORRECT, corrected_value="new", reason_code="OCR", reviewer_id="reviewer", decided_at=datetime.now(UTC),
        ))
        adjudication = self.field_reviews.adjudicate(FieldAdjudicationSubmission(
            tenant_id="acceptance-tenant", field_decision_id=decision.record_id, idempotency_key=f"dataset-adjudication-{uuid4().hex}", request_digest="adjudication-v1",
            status=FieldAdjudicationStatus.GOLD, adjudicator_id="admin", rationale_code="verified", adjudicated_at=datetime.now(UTC),
        ))
        sfx = uuid4().hex
        label = self.datasets.create_label(LabelSubmission("acceptance-tenant", adjudication.record_id, f"dataset-label-{sfx}", "label-v1", "v1"))
        self.assertTrue(label.created)
        self.assertFalse(self.datasets.create_label(LabelSubmission("acceptance-tenant", adjudication.record_id, f"dataset-label-{sfx}", "label-v1", "v1")).created)
        dataset = self.datasets.create_dataset(DatasetSubmission("acceptance-tenant", f"dataset-snapshot-{sfx}", "dataset-v1", "carrier-corrections-v1", (label.record_id,), {"purpose": "held-out-evaluation"}))
        self.assertTrue(dataset.created)
        with self.assertRaises(PackageNotFound):
            self.datasets.create_dataset(DatasetSubmission("other-tenant", f"tenant-cross-{sfx}", "tenant-cross-v1", "bad", (label.record_id,), {"purpose": "bad"}))
        with self.pool.connection() as connection:
            with self.assertRaisesRegex(Exception, "append-only"):
                connection.execute("UPDATE dataset_snapshots SET status='SERVING' WHERE dataset_id=%s", (dataset.record_id,))

    def test_a_fresh_worker_recovers_after_process_death_post_checkpoint(self) -> None:
        run_id = self.repository.submit_package(
            self._worker_submission("insurance", "certificate_of_insurance")
        ).run_id
        process = get_context("spawn").Process(
            target=_run_crashing_worker,
            args=(self.database_url, str(self.settings.artifact_root)),
        )
        process.start()
        process.join(timeout=30)
        self.assertEqual(process.exitcode, 47)
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "RUNNING")

        sleep(_CRASH_LEASE_SECONDS + 0.25)  # Both test-only leases must expire before takeover.
        recovery_worker = LocalWorker(self.settings, owner_id="acceptance-recovery-worker")
        self.assertTrue(recovery_worker.run_once())
        self.assertEqual(self.repository.get_package_by_id(run_id)["status"], "COMPLETED")
        events = self.repository.list_events("acceptance-tenant", run_id) or []
        self.assertEqual(sum(event["event_type"] == "EXECUTION_COMPLETED" for event in events), 1)


class PacketFoundationAcceptanceTests(unittest.TestCase):
    """M3 foundation: incomplete packets remain inspectable, never rejected."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.database_url = _acceptance_database_url()
        apply_migrations(cls.database_url)
        cls.pool = create_pool(cls.database_url)
        cls.documents = ExecutionRepository(cls.pool)
        cls.packets = PacketRepository(cls.pool)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.pool.close()

    def _document_submission(self) -> PackageSubmission:
        nonce = uuid4().hex
        return PackageSubmission(
            tenant_id="acceptance-tenant",
            idempotency_key=f"packet-document-{nonce}",
            request_digest=f"packet-document-request-{nonce}",
            source_artifact={"artifact_id": f"packet-source-{nonce}", "sha256": nonce},
            sector_id="trade_finance",
            document_type_id="bill_of_lading",
            type_version="v1",
            type_digest=f"snapshot-{nonce}",
            execution_context={"packet_acceptance": nonce},
        )

    def test_partial_letter_of_credit_packet_preserves_document_and_missing_set(self) -> None:
        manifest, manifest_digest = resolve_packet_manifest(
            "trade_finance", "letter_of_credit", "v1"
        )
        submission = PacketSubmission(
            tenant_id="acceptance-tenant",
            idempotency_key=f"lc-presentation-{uuid4().hex}",
            request_digest=f"packet-request-{uuid4().hex}",
            sector_id="trade_finance",
            packet_type_id="letter_of_credit",
            packet_version="v1",
            manifest_digest=manifest_digest,
        )
        packet = self.packets.submit_packet(submission)
        replay = self.packets.submit_packet(submission)
        document_run_id = self.documents.submit_package(self._document_submission()).run_id

        self.assertTrue(packet.created)
        self.assertFalse(replay.created)
        self.assertTrue(
            self.packets.attach_document(
                "acceptance-tenant",
                packet.packet_id,
                document_run_id,
                provenance={"classification": "declared", "segmentation": "single_document"},
            )
        )
        self.assertFalse(
            self.packets.attach_document(
                "acceptance-tenant",
                packet.packet_id,
                document_run_id,
                provenance={"classification": "declared", "segmentation": "single_document"},
            )
        )
        evaluation = self.packets.evaluate_completeness(
            "acceptance-tenant", packet.packet_id, manifest, manifest_digest
        )

        self.assertEqual(evaluation["status"], "INCOMPLETE")
        self.assertEqual(
            evaluation["missing_document_types"],
            ["certificate_of_origin", "commercial_invoice", "insurance_document", "packing_list"],
        )
        self.assertEqual(self.packets.get_packet("acceptance-tenant", packet.packet_id)["status"], "INCOMPLETE")
        events = self.packets.list_packet_events("acceptance-tenant", packet.packet_id) or []
        self.assertEqual(
            [event["event_type"] for event in events],
            ["PACKET_REGISTERED", "PACKET_DOCUMENT_ATTACHED", "PACKET_COMPLETENESS_EVALUATED"],
        )
        self.assertEqual(
            evaluation["comparison_rules_deferred"],
            [
                "ports_match_credit",
                "gross_weight_consistent",
                "beneficiary_name_variance",
                "insurance_coverage_matches_cif",
            ],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

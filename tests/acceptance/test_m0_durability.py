"""M0 acceptance checks for the durable execution boundary.

These are deliberately database-backed tests.  They must only run against a
throwaway database whose name starts with ``idp_acceptance_``; see
``scripts/run_m0_acceptance.py`` for the provisioned local entry point.
"""

from __future__ import annotations

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from typing import TypedDict
from urllib.parse import urlparse
from uuid import uuid4

from langgraph.graph import START, StateGraph

from idp_platform.contracts.review import ReviewAction, ReviewDecisionSubmission
from idp_platform.runtime.checkpointer import LeaseLost, open_checkpointer
from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.execution_repository import ExecutionRepository, PackageSubmission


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


class M0DurabilityAcceptanceTests(unittest.TestCase):
    """Acceptance scenarios for idempotency, leases, retries, review, and checkpoints."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.database_url = _acceptance_database_url()
        apply_migrations(cls.database_url)
        cls.pool = create_pool(cls.database_url)
        cls.repository = ExecutionRepository(cls.pool)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.pool.close()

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


if __name__ == "__main__":
    unittest.main(verbosity=2)

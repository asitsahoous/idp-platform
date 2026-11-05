"""Outbox-driven local worker with leases and fencing-token checks."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any
from uuid import UUID

from langgraph.types import Command

from idp_platform.config import Settings
from idp_platform.domains.registry import resolve_type_snapshot
from idp_platform.domains.trade_finance.bill_of_lading.v1.fixture_harness import BillOfLadingFixtureHarness
from idp_platform.providers.parser_gateway import SavedParseArtifactParser
from idp_platform.runtime.checkpointer import open_checkpointer
from idp_platform.runtime.graph_registry import GraphVersionSkew, require_compatible_graph
from idp_platform.runtime.pipeline import build_package_graph
from idp_platform.storage.artifact_store import ArtifactRef, LocalFilesystemArtifactStore
from idp_platform.storage.database import create_pool
from idp_platform.storage.execution_repository import ExecutionRepository

logger = logging.getLogger("idp_platform.worker")


class UnsupportedInput(ValueError):
    pass


class LocalWorker:
    def __init__(self, settings: Settings, owner_id: str = "local-worker"):
        self.settings = settings
        self.owner_id = owner_id

    def run_once(self) -> bool:
        pool = create_pool(self.settings.database_url)
        try:
            repository = ExecutionRepository(pool)
            event = repository.claim_next_outbox(self.owner_id, lease_seconds=300)
            if event is None:
                return False
            run_id = event["aggregate_id"]
            claim_token = event["claim_token"]
            lease = None
            try:
                row = repository.get_package_by_id(run_id)
                if row is None:
                    repository.mark_outbox_published(event["event_id"], claim_token)
                    return True
                if row["status"] in {"COMPLETED", "FAILED"}:
                    repository.mark_outbox_published(event["event_id"], claim_token)
                    return True
                if row["status"] == "WAITING_REVIEW" and event["event_type"] == "PACKAGE_SUBMITTED":
                    # A redelivered initial dispatch must never fresh-invoke a parked thread.
                    repository.mark_outbox_published(event["event_id"], claim_token)
                    return True
                resume_decision = None
                if event["event_type"] == "PACKAGE_RESUME_REQUESTED":
                    decision_id = UUID(event["payload"]["decision_id"])
                    decision = repository.load_review_decision(run_id, decision_id)
                    if decision is None:
                        raise UnsupportedInput("No pending review decision exists for the resume request")
                    resume_decision = decision
                elif event["event_type"] != "PACKAGE_SUBMITTED":
                    raise UnsupportedInput(f"Unsupported outbox event: {event['event_type']}")
                lease = repository.acquire_execution_lease(run_id, self.owner_id, lease_seconds=600)
                if lease is None:
                    repository.release_outbox_claim(event["event_id"], claim_token)
                    return False
                if not repository.append_fenced_event(
                    run_id,
                    lease["fencing_token"],
                    lease["generation"],
                    "EXECUTION_RESUMED" if resume_decision else "EXECUTION_STARTED",
                    {"worker_id": self.owner_id, "decision_id": str(resume_decision["decision_id"])}
                    if resume_decision else {"worker_id": self.owner_id},
                    status="RUNNING",
                    current_node="review_gate" if resume_decision else "extract",
                ):
                    repository.release_outbox_claim(event["event_id"], claim_token)
                    return False
                result = self._execute_graph(repository, row, run_id, lease, resume_decision)
                if "__interrupt__" in result:
                    if not repository.mark_execution_parked(
                        run_id, lease["fencing_token"], lease["generation"]
                    ):
                        repository.release_outbox_claim(event["event_id"], claim_token)
                        return False
                    repository.release_execution_lease(
                        run_id, lease["fencing_token"], lease["generation"]
                    )
                    repository.mark_outbox_published(event["event_id"], claim_token)
                    return True
                manifest = result["manifest"]
                manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
                manifest_ref = LocalFilesystemArtifactStore(self.settings.artifact_root).put(
                    f"runs/{run_id}/manifest.json", manifest_bytes, "application/json"
                )
                finished = repository.complete_execution(
                    run_id,
                    lease["fencing_token"],
                    lease["generation"],
                    {
                        "acceptance_state": manifest["acceptance_state"],
                        "manifest_artifact_id": manifest_ref.artifact_id,
                        "manifest_sha256": manifest_ref.sha256,
                    },
                    review_decision_id=resume_decision["decision_id"] if resume_decision else None,
                )
                if finished:
                    repository.mark_outbox_published(event["event_id"], claim_token)
                    repository.release_execution_lease(
                        run_id, lease["fencing_token"], lease["generation"]
                    )
                    return True
                repository.release_outbox_claim(event["event_id"], claim_token)
                return False
            except GraphVersionSkew as exc:
                logger.warning("Package quarantined for graph version skew", extra={"run_id": str(run_id)})
                if lease is None:
                    lease = repository.acquire_execution_lease(run_id, self.owner_id, lease_seconds=600)
                if lease:
                    quarantined = repository.append_fenced_event(
                        run_id,
                        lease["fencing_token"],
                        lease["generation"],
                        "EXECUTION_QUARANTINED",
                        {"reason": "BLOCKED_VERSION_SKEW", "detail": str(exc)},
                        status="BLOCKED_VERSION_SKEW",
                        current_node="QUARANTINE",
                    )
                    if quarantined:
                        repository.mark_outbox_published(event["event_id"], claim_token)
                        repository.release_execution_lease(
                            run_id, lease["fencing_token"], lease["generation"]
                        )
                        return True
                repository.release_outbox_claim(event["event_id"], claim_token)
                return False
            except Exception as exc:
                logger.exception("Package execution failed", extra={"run_id": str(run_id)})
                if lease is None:
                    lease = repository.acquire_execution_lease(run_id, self.owner_id, lease_seconds=600)
                if lease:
                    recorded = repository.append_fenced_event(
                        run_id,
                        lease["fencing_token"],
                        lease["generation"],
                        "EXECUTION_FAILED",
                        {"error_code": type(exc).__name__},
                        status="FAILED",
                        current_node="FAILED",
                    )
                    if recorded:
                        repository.mark_outbox_published(event["event_id"], claim_token)
                        return True
                repository.release_outbox_claim(event["event_id"], claim_token)
                return False
        finally:
            pool.close()

    def run_forever(self, poll_interval: float = 1.0) -> None:
        while True:
            did_work = self.run_once()
            if not did_work:
                time.sleep(poll_interval)

    def _execute_graph(
        self,
        repository: ExecutionRepository,
        row: dict[str, Any],
        run_id: UUID,
        lease: dict[str, Any],
        resume_decision: dict[str, Any] | None,
    ) -> dict[str, Any]:
        if (row["sector_id"], row["document_type_id"], row["type_version"]) != (
            "trade_finance", "bill_of_lading", "v1"
        ):
            raise UnsupportedInput("No executable handler is registered for the pinned type snapshot")
        snapshot = resolve_type_snapshot(row["sector_id"], row["document_type_id"], row["type_version"])
        if snapshot.digest != row["type_digest"]:
            raise UnsupportedInput("Pinned type snapshot digest does not match the local pack")
        context = row["execution_context"]
        if context.get("graph_version") != row["graph_version"] or context.get("type_snapshot", {}).get("digest") != row["type_digest"]:
            raise UnsupportedInput("Pinned execution context does not match package version fields")
        require_compatible_graph(context)
        ref = ArtifactRef(**row["source_artifact"])
        raw = LocalFilesystemArtifactStore(self.settings.artifact_root).get(ref)
        try:
            parse_artifact = SavedParseArtifactParser().parse(ref, raw)
        except ValueError as exc:
            raise UnsupportedInput(str(exc)) from exc
        pack = Path(__file__).parents[1] / "domains" / row["sector_id"] / row["document_type_id"] / row["type_version"]
        schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))

        def prepare_review_case(graph_run_id: str, exception_fields: list[str]) -> str:
            if graph_run_id != str(run_id):
                raise UnsupportedInput("Graph run ID does not match the leased package")
            return str(
                repository.prepare_review_case(
                    run_id,
                    lease["fencing_token"],
                    lease["generation"],
                    exception_fields,
                )
            )

        with open_checkpointer(self.settings.database_url) as checkpointer:
            graph = build_package_graph(
                BillOfLadingFixtureHarness(),
                checkpointer,
                prepare_review_case=prepare_review_case,
            )
            config = {"configurable": {"thread_id": str(run_id)}}
            if resume_decision:
                return graph.invoke(
                    Command(resume=resume_decision["decision"]),
                    config=config,
                    durability="sync",
                )
            return graph.invoke(
                {
                    "run_id": str(run_id),
                    "type_snapshot": {
                        "sector_id": snapshot.sector_id,
                        "document_type_id": snapshot.document_type_id,
                        "version": snapshot.version,
                        "digest": snapshot.digest,
                    },
                    "execution_context": context,
                    "parse_artifact": parse_artifact,
                    "source_artifact_id": ref.artifact_id,
                    "source_artifact_sha256": ref.sha256,
                    "schema": schema,
                },
                config=config,
                durability="sync",
            )

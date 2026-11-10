"""Outbox-driven local worker with leases and fencing-token checks."""

from __future__ import annotations

import json
import logging
import time
import hashlib
from dataclasses import asdict
from pathlib import Path
from threading import Event, Thread
from typing import Any
from uuid import UUID

from langgraph.types import Command

from idp_platform.config import Settings
from idp_platform.domains.registry import (
    domain_pack_path,
    resolve_domain_binding,
    resolve_element_snapshot_refs,
    resolve_retry_policy,
    resolve_routing_profile,
    resolve_type_snapshot,
)
from idp_platform.providers.domain_harness import create_domain_harness
from idp_platform.providers.model_gateway import ModelGateway, OllamaModelGateway
from idp_platform.providers.parser_gateway import DoclingSandboxParser, SavedParseArtifactParser
from idp_platform.runtime.checkpointer import LeaseLost, open_checkpointer
from idp_platform.runtime.graph_registry import GraphVersionSkew, require_compatible_graph
from idp_platform.runtime.pipeline import build_package_graph, package_recursion_limit
from idp_platform.runtime.segment_fanout import (
    queue_segment_fanout,
    register_fanout_packet,
    segments_eligible_for_fanout,
)
from idp_platform.runtime.packet_stages import Classification, best_effort_extraction, propose_document_type
from idp_platform.runtime.worker_intake_stages import record_worker_intake_stages
from idp_platform.storage.artifact_store import ArtifactRef, LocalFilesystemArtifactStore
from idp_platform.storage.database import create_pool
from idp_platform.storage.execution_repository import ExecutionRepository

logger = logging.getLogger("idp_platform.worker")


class UnsupportedInput(ValueError):
    pass


class _LeaseHeartbeat:
    """Keep worker ownership live while a graph step is executing."""

    def __init__(
        self, repository: ExecutionRepository, run_id: UUID, lease: dict[str, Any],
        event_id: UUID, claim_token: UUID, *, execution_lease_seconds: int,
        outbox_lease_seconds: int, interval_seconds: float = 90.0,
    ) -> None:
        self.repository = repository
        self.run_id = run_id
        self.lease = lease
        self.event_id = event_id
        self.claim_token = claim_token
        self.execution_lease_seconds = execution_lease_seconds
        self.outbox_lease_seconds = outbox_lease_seconds
        self.interval_seconds = interval_seconds
        self.stop_event = Event()
        self.lost = Event()
        self.thread = Thread(target=self._run, name=f"idp-lease-{run_id}", daemon=True)

    def start(self) -> None:
        self.thread.start()

    def close(self) -> None:
        self.stop_event.set()
        self.thread.join(timeout=self.interval_seconds + 5)

    def ensure_current(self) -> None:
        if self.lost.is_set():
            raise LeaseLost("Lease or outbox claim was lost while the graph was running")

    def _run(self) -> None:
        while not self.stop_event.wait(self.interval_seconds):
            try:
                execution_ok = self.repository.renew_execution_lease(
                    self.run_id,
                    self.lease["fencing_token"],
                    self.lease["generation"],
                    self.execution_lease_seconds,
                )
                outbox_ok = self.repository.renew_outbox_claim(
                    self.event_id, self.claim_token, self.outbox_lease_seconds
                )
            except Exception:
                logger.exception("Lease heartbeat failed", extra={"run_id": str(self.run_id)})
                self.lost.set()
                return
            if not execution_ok or not outbox_ok:
                self.lost.set()
                return


class LocalWorker:
    """Run one durable local execution at a time.

    Production uses conservative lease and claim durations.  Explicit shorter
    values are useful only for controlled local recovery tests, where a killed
    process must become reclaimable without a multi-minute wait.
    """

    def __init__(
        self,
        settings: Settings,
        owner_id: str = "local-worker",
        *,
        execution_lease_seconds: int = 600,
        outbox_lease_seconds: int = 300,
        heartbeat_interval_seconds: float = 90.0,
    ):
        if execution_lease_seconds < 1 or outbox_lease_seconds < 1 or heartbeat_interval_seconds <= 0:
            raise ValueError("Worker lease, claim, and heartbeat intervals must be positive")
        self.settings = settings
        self.owner_id = owner_id
        self.execution_lease_seconds = execution_lease_seconds
        self.outbox_lease_seconds = outbox_lease_seconds
        self.heartbeat_interval_seconds = heartbeat_interval_seconds

    def run_once(self) -> bool:
        pool = create_pool(self.settings.database_url)
        try:
            repository = ExecutionRepository(pool)
            event = repository.claim_next_outbox(self.owner_id, lease_seconds=self.outbox_lease_seconds)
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
                from idp_platform.learning.tenant_overlays import hydrate_tenant_overlays

                hydrate_tenant_overlays(pool, row["tenant_id"])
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
                lease = repository.acquire_execution_lease(
                    run_id, self.owner_id, lease_seconds=self.execution_lease_seconds
                )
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
                heartbeat = _LeaseHeartbeat(
                    repository,
                    run_id,
                    lease,
                    event["event_id"],
                    claim_token,
                    execution_lease_seconds=self.execution_lease_seconds,
                    outbox_lease_seconds=self.outbox_lease_seconds,
                    interval_seconds=self.heartbeat_interval_seconds,
                )
                heartbeat.start()
                try:
                    result = self._execute_graph(repository, row, run_id, lease, resume_decision)
                    heartbeat.ensure_current()
                finally:
                    heartbeat.close()
                if result.get("__intake_parked__"):
                    repository.mark_outbox_published(event["event_id"], claim_token)
                    repository.release_execution_lease(
                        run_id, lease["fencing_token"], lease["generation"]
                    )
                    return True
                if result.get("__intake_fanout__"):
                    manifest = {
                        "acceptance_state": "SEGMENT_FAN_OUT",
                        "child_run_ids": result["child_run_ids"],
                        "proposed_segments": result.get("proposed_segments", []),
                        "packet_id": result.get("packet_id"),
                    }
                    manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
                    manifest_ref = LocalFilesystemArtifactStore(self.settings.artifact_root).put(
                        f"runs/{run_id}/manifest.json", manifest_bytes, "application/json"
                    )
                    if repository.complete_execution(
                        run_id,
                        lease["fencing_token"],
                        lease["generation"],
                        {
                            "acceptance_state": manifest["acceptance_state"],
                            "manifest_artifact_id": manifest_ref.artifact_id,
                            "manifest_sha256": manifest_ref.sha256,
                            "child_run_ids": result["child_run_ids"],
                            "packet_id": result.get("packet_id"),
                        },
                    ):
                        repository.mark_outbox_published(event["event_id"], claim_token)
                        repository.release_execution_lease(
                            run_id, lease["fencing_token"], lease["generation"]
                        )
                        return True
                    repository.release_outbox_claim(event["event_id"], claim_token)
                    return False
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
                if not repository.renew_execution_lease(
                    run_id,
                    lease["fencing_token"],
                    lease["generation"],
                    self.execution_lease_seconds,
                ):
                    raise LeaseLost("Lost lease before immutable manifest publication")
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
                    lease = repository.acquire_execution_lease(
                        run_id, self.owner_id, lease_seconds=self.execution_lease_seconds
                    )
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
            except LeaseLost:
                logger.warning("Worker ownership lost; leaving outbox event for recovery", extra={"run_id": str(run_id)})
                repository.release_outbox_claim(event["event_id"], claim_token)
                return False
            except Exception as exc:
                logger.exception("Package execution failed", extra={"run_id": str(run_id)})
                if lease is None:
                    lease = repository.acquire_execution_lease(
                        run_id, self.owner_id, lease_seconds=self.execution_lease_seconds
                    )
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
        # Reject unavailable builds before interpreting their domain pins.
        context = row["execution_context"]
        require_compatible_graph(context)
        from idp_platform.domains.tenant_pack import (
            load_tenant_runtime,
            make_tenant_binding,
            tenant_element_snapshot_refs,
            tenant_retry_policy,
            tenant_routing_profile,
            tenant_type_snapshot,
        )
        from idp_platform.learning.tenant_overlays import hydrate_tenant_overlays

        hydrate_tenant_overlays(repository.pool, row["tenant_id"])
        tenant_row = load_tenant_runtime(repository.pool, row["tenant_id"], row["document_type_id"])
        tenant_runtime = bool(tenant_row and tenant_row.get("status") == "draft_extract")
        if tenant_runtime:
            binding = make_tenant_binding(tenant_row)
            retry_policy = tenant_retry_policy(tenant_row)
            routing_profile = tenant_routing_profile(tenant_row)
            element_contract = binding.element_contract
            element_skill_snapshots, element_cell_snapshots = tenant_element_snapshot_refs(tenant_row)
            snapshot = tenant_type_snapshot(tenant_row)
        else:
            binding = resolve_domain_binding(row["sector_id"], row["document_type_id"], row["type_version"])
            retry_policy = resolve_retry_policy(binding)
            routing_profile = resolve_routing_profile(binding)
            element_contract = binding.element_contract
            element_skill_snapshots, element_cell_snapshots = resolve_element_snapshot_refs(binding)
            snapshot = resolve_type_snapshot(row["sector_id"], row["document_type_id"], row["type_version"])
        if snapshot.digest != row["type_digest"]:
            raise UnsupportedInput("Pinned type snapshot digest does not match the local pack")
        from idp_platform.evaluation.routing import canonical_routing_profile_dict

        normalized_expected_routing = canonical_routing_profile_dict(routing_profile)
        normalized_pinned_routing = canonical_routing_profile_dict(context.get("routing_profile"))
        if (context.get("graph_version") != row["graph_version"]
                or context.get("type_snapshot", {}).get("digest") != row["type_digest"]
                or context.get("rules_version") != binding.rules_version
                or context.get("model_registry_version") != binding.model_registry_version
                or context.get("prompt_builder_version") != binding.prompt_builder_version
                or context.get("retry_policy") != retry_policy
                or context.get("element_contract") != element_contract
                or normalized_pinned_routing != normalized_expected_routing
                or context.get("element_skill_snapshots") != [asdict(item) for item in element_skill_snapshots]
                or context.get("element_cell_snapshots") != [asdict(item) for item in element_cell_snapshots]):
            raise UnsupportedInput("Pinned execution context does not match package version fields")
        ref = ArtifactRef(**row["source_artifact"])
        raw = LocalFilesystemArtifactStore(self.settings.artifact_root).get(ref)
        if tenant_runtime:
            fixture_digest = ""
            is_saved_parse_json = ref.media_type in {"application/json", "application/vnd.idp.parse+json"}
            schema = dict(tenant_row["schema_json"])
        else:
            pack = domain_pack_path(row["sector_id"], row["document_type_id"], row["type_version"])
            fixture_digest = hashlib.sha256((pack / binding.fixture_filename).read_bytes()).hexdigest()
            is_saved_parse_json = (
                ref.media_type in {"application/json", "application/vnd.idp.parse+json"}
                or ref.sha256 == fixture_digest
            )
            schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))
        try:
            parse_artifact = (
                SavedParseArtifactParser().parse(ref, raw)
                if is_saved_parse_json
                else DoclingSandboxParser().parse(ref, raw)
            )
        except ValueError as exc:
            raise UnsupportedInput(str(exc)) from exc
        if not is_saved_parse_json:
            # Sandbox output becomes a first-class, digest-verified canonical parse artifact so later
            # stages (classifier/splitter, review overlays) read the same bytes the graph saw.
            parse_bytes = json.dumps(parse_artifact, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            parse_ref = LocalFilesystemArtifactStore(self.settings.artifact_root).put(
                f"runs/{run_id}/parse.json", parse_bytes, "application/vnd.idp.parse+json")
            if not repository.event_exists(run_id, "PARSE_ARTIFACT_RECORDED"):
                repository.append_fenced_event(
                    run_id, lease["fencing_token"], lease["generation"], "PARSE_ARTIFACT_RECORDED",
                    {"parse_artifact_id": parse_ref.artifact_id, "parse_artifact_sha256": parse_ref.sha256,
                     "source_artifact_sha256": ref.sha256})
        skip_intake_stages = (not tenant_runtime) and is_saved_parse_json and ref.sha256 == fixture_digest
        if resume_decision is None and not skip_intake_stages:
            intake_outcome = record_worker_intake_stages(
                repository,
                run_id=run_id,
                fencing_token=lease["fencing_token"],
                generation=lease["generation"],
                parse_artifact=parse_artifact,
                pinned_document_type_id=row["document_type_id"],
                tenant_id=row["tenant_id"],
            )
            fanout_children: list[dict[str, Any]] = []
            if repository.event_exists(run_id, "INTAKE_SEGMENT_FANOUT"):
                recorded = repository.latest_event_payload(run_id, "INTAKE_SEGMENT_FANOUT")
                if recorded and recorded.get("child_runs"):
                    return {
                        "__intake_fanout__": True,
                        "child_run_ids": [item["child_run_id"] for item in recorded["child_runs"]],
                        "proposed_segments": recorded.get("proposed_segments", []),
                        "packet_id": recorded.get("packet_id"),
                    }
            if segments_eligible_for_fanout(intake_outcome.proposed_segments):
                fanout_children = queue_segment_fanout(
                    repository,
                    LocalFilesystemArtifactStore(self.settings.artifact_root),
                    tenant_id=row["tenant_id"],
                    parent_run_id=run_id,
                    parse_artifact=parse_artifact,
                    outcome=intake_outcome,
                )
            if fanout_children:
                packet_id = register_fanout_packet(
                    repository.pool,
                    tenant_id=row["tenant_id"],
                    sector_id=row["sector_id"],
                    parent_run_id=run_id,
                    child_runs=fanout_children,
                )
                repository.append_fenced_event(
                    run_id,
                    lease["fencing_token"],
                    lease["generation"],
                    "INTAKE_SEGMENT_FANOUT",
                    {
                        "proposed_segments": [dict(item) for item in intake_outcome.proposed_segments],
                        "child_runs": fanout_children,
                        "packet_id": packet_id,
                    },
                )
                return {
                    "__intake_fanout__": True,
                    "child_run_ids": [item["child_run_id"] for item in fanout_children],
                    "proposed_segments": [dict(item) for item in intake_outcome.proposed_segments],
                    "packet_id": packet_id,
                }
            if not intake_outcome.segmentation_confirmed or not intake_outcome.pinned_type_matches:
                classification = Classification(
                    intake_outcome.classification_disposition,
                    intake_outcome.classification_document_type_id,
                    intake_outcome.classification_candidates,
                    intake_outcome.classification_reason_code,
                    {},
                )
                proposal = propose_document_type(parse_artifact, classification)
                if proposal and not repository.event_exists(run_id, "TYPE_ONBOARDING_PROPOSED"):
                    repository.append_fenced_event(
                        run_id, lease["fencing_token"], lease["generation"],
                        "TYPE_ONBOARDING_PROPOSED", proposal,
                    )
                field_gateway = (
                    OllamaModelGateway(
                        model=self.settings.ollama_model,
                        structured_model=self.settings.ollama_structured_model,
                        vision_model=self.settings.ollama_vision_model,
                        base_url=self.settings.ollama_base_url,
                    )
                    if self.settings.model_provider == "ollama"
                    else None
                )
                effort = best_effort_extraction(parse_artifact, model_gateway=field_gateway)
                if not repository.event_exists(run_id, "BEST_EFFORT_EXTRACTION_RECORDED"):
                    repository.append_fenced_event(
                        run_id, lease["fencing_token"], lease["generation"],
                        "BEST_EFFORT_EXTRACTION_RECORDED", effort,
                    )
                repository.append_fenced_event(
                    run_id,
                    lease["fencing_token"],
                    lease["generation"],
                    "INTAKE_STAGE_REVIEW_REQUIRED",
                    {
                        "reason": "classify_split_not_ready",
                        "segmentation_confirmed": intake_outcome.segmentation_confirmed,
                        "pinned_type_matches": intake_outcome.pinned_type_matches,
                        "proposed_segments": [dict(item) for item in intake_outcome.proposed_segments],
                        "non_identified_stack": True,
                    },
                    status="WAITING_REVIEW",
                    current_node="classify_split",
                )
                return {"__intake_parked__": True}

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

        def execute_attempt(
            operation_key: str, attempt_input: dict[str, Any], compute: Any
        ) -> dict[str, Any]:
            request_digest = hashlib.sha256(
                json.dumps(
                    {
                        "execution_context": context,
                        "operation_key": operation_key,
                        "input": attempt_input,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                    default=str,
                ).encode("utf-8")
            ).hexdigest()
            reservation = repository.reserve_execution_attempt(
                run_id, lease["fencing_token"], lease["generation"], operation_key, request_digest
            )
            if reservation.completed_result is not None:
                return reservation.completed_result
            # Automatic reservation adoption is limited to this deterministic
            # fixture adapter. External providers need explicit unknown-result
            # reconciliation or provider-supported idempotency before reuse.
            result = compute()
            return repository.complete_execution_attempt(
                run_id,
                lease["fencing_token"],
                lease["generation"],
                reservation.attempt_id,
                request_digest,
                result,
            )

        model_gateway: ModelGateway | None = (
            OllamaModelGateway(
                model=self.settings.ollama_model,
                structured_model=self.settings.ollama_structured_model,
                vision_model=self.settings.ollama_vision_model,
                base_url=self.settings.ollama_base_url,
            )
            if self.settings.model_provider == "ollama"
            else None
        )

        with open_checkpointer(
            self.settings.database_url,
            run_id=run_id,
            token=lease["fencing_token"],
            generation=lease["generation"],
        ) as checkpointer:
            graph = build_package_graph(
                create_domain_harness(
                    binding,
                    routing_profile=routing_profile,
                    retry_policy=retry_policy,
                    element_contract=element_contract,
                    model_gateway=model_gateway,
                ),
                checkpointer,
                prepare_review_case=prepare_review_case,
                execute_attempt=execute_attempt,
            )
            config = {
                "configurable": {"thread_id": str(run_id)},
                "recursion_limit": package_recursion_limit(schema, retry_policy),
            }
            checkpoint = checkpointer.get_tuple(config)
            if checkpoint is not None:
                snapshot = graph.get_state(config)
                if snapshot.values.get("manifest") and not snapshot.interrupts:
                    return dict(snapshot.values)
                if snapshot.interrupts:
                    if resume_decision:
                        return graph.invoke(
                            Command(resume=resume_decision["decision"]), config=config, durability="sync"
                        )
                    return {"__interrupt__": snapshot.interrupts}
                # This is crash recovery after an ordinary graph step. It must
                # continue the saved thread rather than replay initial input.
                return graph.invoke(None, config=config, durability="sync")
            if resume_decision:
                raise UnsupportedInput("Resume requested without a durable graph checkpoint")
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
                    "retry_policy": retry_policy,
                    "element_contract": element_contract,
                },
                config=config,
                durability="sync",
            )

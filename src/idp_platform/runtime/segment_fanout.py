"""Queue one extraction run per recognized page-bounded segment."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any
from uuid import UUID

from idp_platform.runtime.execution_pins import execution_context_dict
from idp_platform.runtime.graph_registry import current_graph_build
from idp_platform.storage.hint_repository import HintRepository
from idp_platform.runtime.packet_stages import extraction_registered
from idp_platform.runtime.parse_artifact_slice import slice_parse_artifact
from idp_platform.runtime.worker_intake_stages import WorkerIntakeStageOutcome
from idp_platform.domains.registry import (
    resolve_domain_binding,
    resolve_executable_binding,
    resolve_packet_manifest,
    resolve_type_snapshot,
)
from idp_platform.contracts.packet import PacketSubmission
from idp_platform.storage.execution_repository import PackageSubmission
from idp_platform.contracts.base import ArtifactRef
from idp_platform.storage.artifact_store import LocalFilesystemArtifactStore
from idp_platform.storage.packet_repository import PacketRepository


def segments_eligible_for_fanout(segments: tuple[dict[str, Any], ...]) -> bool:
    if len(segments) < 2:
        return False
    for segment in segments:
        document_type_id = segment.get("document_type_id")
        if not isinstance(document_type_id, str) or not extraction_registered(document_type_id):
            return False
        pages = segment.get("pages")
        if not isinstance(pages, list) or not pages:
            return False
    return True


def _build_submission(
    *,
    repository: Any,
    tenant_id: str,
    idempotency_key: str,
    artifact_dict: dict[str, Any],
    sector_id: str,
    document_type_id: str,
    type_version: str,
) -> tuple[PackageSubmission, Any]:
    snapshot = resolve_type_snapshot(sector_id, document_type_id, type_version)
    binding = resolve_domain_binding(sector_id, document_type_id, type_version)
    hints = HintRepository(repository.pool)
    hints.mine(tenant_id, "segment-fanout")
    catalog = hints.freeze_catalog(tenant_id, snapshot.document_type_id, snapshot.digest)
    request_digest = hashlib.sha256(
        json.dumps(
            {
                "tenant_id": tenant_id,
                "source_sha256": artifact_dict["sha256"],
                "media_type": artifact_dict["media_type"],
                "sector_id": sector_id,
                "document_type_id": document_type_id,
                "type_version": type_version,
                "type_digest": snapshot.digest,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    graph_build = current_graph_build()
    return PackageSubmission(
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
        request_digest=request_digest,
        source_artifact=artifact_dict,
        sector_id=snapshot.sector_id,
        document_type_id=snapshot.document_type_id,
        type_version=snapshot.version,
        type_digest=snapshot.digest,
        execution_context=execution_context_dict(binding, hint_catalog=catalog),
        graph_version=graph_build.graph_version,
        state_schema_version=graph_build.state_schema_version,
    ), catalog


def queue_segment_fanout(
    repository: Any,
    artifacts: LocalFilesystemArtifactStore,
    *,
    tenant_id: str,
    parent_run_id: UUID,
    parse_artifact: dict[str, Any],
    outcome: WorkerIntakeStageOutcome,
) -> list[dict[str, Any]]:
    """Submit child package runs for each proposed segment; return queued segment metadata."""
    if not segments_eligible_for_fanout(outcome.proposed_segments):
        return []
    queued: list[dict[str, Any]] = []
    for index, segment in enumerate(outcome.proposed_segments):
        document_type_id = segment["document_type_id"]
        binding = resolve_executable_binding(document_type_id)
        pages = tuple(int(page) for page in segment["pages"])
        sliced = slice_parse_artifact(parse_artifact, pages)
        canonical_base = {key: value for key, value in sliced.items() if key != "source_sha256"}
        segment_body_digest = hashlib.sha256(
            json.dumps(canonical_base, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        segment_document = {**sliced, "source_sha256": segment_body_digest}
        content = json.dumps(segment_document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
            "utf-8"
        )
        stored = artifacts.put(
            f"runs/{parent_run_id}/segments/{index}-{document_type_id}.parse.json",
            content,
            "application/vnd.idp.parse+json",
        )
        artifact_dict = asdict(
            ArtifactRef(
                artifact_id=stored.artifact_id,
                sha256=stored.sha256,
                media_type=stored.media_type,
                byte_length=stored.byte_length,
            )
        )
        idempotency_key = f"{parent_run_id}:segment:{index}:{document_type_id}"
        submission, catalog = _build_submission(
            repository=repository,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            artifact_dict=artifact_dict,
            sector_id=binding.sector_id,
            document_type_id=binding.document_type_id,
            type_version=binding.version,
        )
        result = repository.submit_package(submission)
        HintRepository(repository.pool).bind(result.run_id, tenant_id, catalog, bound_by="segment-fanout")
        queued.append(
            {
                "child_run_id": str(result.run_id),
                "document_type_id": document_type_id,
                "pages": list(pages),
                "segment_index": index,
                "created": result.created,
            }
        )
    return queued


def register_fanout_packet(
    pool: Any,
    *,
    tenant_id: str,
    sector_id: str,
    parent_run_id: UUID,
    child_runs: list[dict[str, Any]],
) -> str | None:
    """Attach segment child runs to a trade-finance letter_of_credit packet when eligible."""
    if sector_id != "trade_finance" or len(child_runs) < 2:
        return None
    _, manifest_digest = resolve_packet_manifest("trade_finance", "letter_of_credit", "v1")
    request_digest = hashlib.sha256(
        json.dumps(
            {"parent_run_id": str(parent_run_id), "child_runs": child_runs},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    packets = PacketRepository(pool)
    packet_id = packets.submit_packet(
        PacketSubmission(
            tenant_id=tenant_id,
            idempotency_key=f"fanout-packet:{parent_run_id}",
            request_digest=request_digest,
            sector_id="trade_finance",
            packet_type_id="letter_of_credit",
            packet_version="v1",
            manifest_digest=manifest_digest,
        )
    ).packet_id
    for child in child_runs:
        packets.attach_document(
            tenant_id,
            packet_id,
            UUID(child["child_run_id"]),
            provenance={
                "origin": "segment_fanout",
                "parent_run_id": str(parent_run_id),
                "segment_index": child["segment_index"],
                "document_type_id": child["document_type_id"],
            },
            original_pages=tuple(int(page) for page in child["pages"]),
        )
    return str(packet_id)

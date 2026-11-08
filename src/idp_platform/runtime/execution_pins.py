"""Shared execution-context pins for prompt set, hints, and live routing."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any
from uuid import uuid4

from idp_platform.config import Settings, get_settings
from idp_platform.contracts.base import ExecutionContext
from idp_platform.domains.registry import (
    DomainBinding,
    resolve_element_snapshot_refs,
    resolve_retry_policy,
    resolve_routing_profile,
    resolve_type_snapshot,
)
from idp_platform.runtime.graph_registry import current_graph_build
from idp_platform.runtime.prompt_assembly import prompt_set_sha256
from idp_platform.runtime.routing_overlay import overlay_live_model_routing
from idp_platform.storage.hint_repository import EMPTY_HINT_CATALOG_SHA256, HintCatalog


def pinned_routing_profile(binding: DomainBinding, settings: Settings | None = None):
    settings = settings or get_settings()
    return overlay_live_model_routing(
        resolve_routing_profile(binding), binding.document_type_id, settings
    )


def execution_context_dict(
    binding: DomainBinding,
    *,
    hint_catalog: HintCatalog | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    snapshot = resolve_type_snapshot(binding.sector_id, binding.document_type_id, binding.version)
    retry_policy = resolve_retry_policy(binding)
    routing_profile = pinned_routing_profile(binding, settings)
    element_skill_snapshots, element_cell_snapshots = resolve_element_snapshot_refs(binding)
    graph_build = current_graph_build()
    catalog = hint_catalog or HintCatalog(EMPTY_HINT_CATALOG_SHA256, [], [])
    return asdict(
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
            hint_set_sha256=catalog.digest,
        )
    )

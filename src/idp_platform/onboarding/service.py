"""Approve or reject a parked unknown-document onboarding proposal."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any
from uuid import UUID

from psycopg_pool import ConnectionPool

from idp_platform.domains.document_types import modeled_document_types
from idp_platform.learning.overlays import REGISTRY
from idp_platform.learning.tenant_overlays import hydrate_tenant_overlays, persist_current_overlays
from idp_platform.onboarding.pack_builder import build_draft_pack
from idp_platform.storage.tenant_type_repository import TenantTypeRepository

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_-]{0,79}$")


def _sha(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def decide_onboarding(
    pool: ConnectionPool,
    *,
    tenant_id: str,
    run_id: UUID,
    principal_subject: str,
    action: str,
    type_id: str | None,
    display_name: str | None,
    sector_id: str,
    markers: list[str] | None,
    fields: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    repo = TenantTypeRepository(pool)
    with pool.connection() as conn:
        run = conn.execute(
            "SELECT run_id, tenant_id, status, current_node FROM package_runs WHERE run_id=%s AND tenant_id=%s",
            (run_id, tenant_id),
        ).fetchone()
        proposal_event = conn.execute(
            """SELECT payload FROM execution_events
               WHERE run_id=%s AND event_type='TYPE_ONBOARDING_PROPOSED'
               ORDER BY event_id DESC LIMIT 1""",
            (run_id,),
        ).fetchone()
        effort_event = conn.execute(
            """SELECT payload FROM execution_events
               WHERE run_id=%s AND event_type='BEST_EFFORT_EXTRACTION_RECORDED'
               ORDER BY event_id DESC LIMIT 1""",
            (run_id,),
        ).fetchone()
    if run is None:
        raise LookupError("Package not found")
    if run["status"] != "WAITING_REVIEW":
        raise ValueError("Onboarding decisions apply only to WAITING_REVIEW packages")
    if proposal_event is None:
        raise ValueError("No onboarding proposal exists for this run")
    proposal = dict(proposal_event["payload"] or {})
    if action == "reject":
        repo.complete_onboarding(
            run_id=run_id,
            tenant_id=tenant_id,
            event_type="TYPE_ONBOARDING_REJECTED",
            payload={"runtime_mutation": "none"},
            status="COMPLETED",
            current_node="onboarding_rejected",
        )
        return {"action": "reject", "status": "COMPLETED", "runtime_mutation": "none"}

    resolved_type = (type_id or proposal.get("proposed_type_id") or "unidentified_document").strip()
    resolved_name = (display_name or proposal.get("proposed_display_name") or resolved_type).strip()
    if not _IDENTIFIER.fullmatch(resolved_type) or not _IDENTIFIER.fullmatch(sector_id):
        raise ValueError("type_id and sector_id must be lowercase identifiers")
    if resolved_type in modeled_document_types():
        raise ValueError("Cannot onboard a type that already has a modeled platform pack")
    resolved_markers = list(markers or proposal.get("suggested_markers") or [])
    if len(resolved_markers) < 2:
        raise ValueError("At least two classification markers are required")
    confirmed_fields = list(fields or [])
    if not confirmed_fields:
        effort = dict(effort_event["payload"] or {}) if effort_event else {}
        confirmed_fields = list(effort.get("proposed_fields") or [])
    pack = build_draft_pack(
        type_id=resolved_type,
        display_name=resolved_name,
        sector_id=sector_id,
        version="v1",
        fields=confirmed_fields,
        observed_element_kinds=list(proposal.get("observed_element_kinds") or ["Text"]),
        salient_terms=list(proposal.get("salient_terms") or []),
    )
    status = "draft_extract" if pack["schema"]["fields"] else "recognized"
    payload = {
        "type_id": resolved_type,
        "display_name": resolved_name,
        "sector_id": sector_id,
        "markers": resolved_markers,
        "fields": confirmed_fields,
        "status": status,
        "human_registered": True,
        "runtime_mutation": "tenant_taxonomy",
    }
    repo.upsert(
        tenant_id=tenant_id,
        type_id=resolved_type,
        display_name=resolved_name,
        sector_id=sector_id,
        version="v1",
        status=status,
        markers=resolved_markers,
        schema_json=pack["schema"],
        element_contract_json=pack["element_contract"],
        retry_policy_json=pack["retry_policy"],
        routing_profile_json=pack["routing_profile"],
        cells_json=pack["cells"],
        source_run_id=run_id,
        approved_by=principal_subject,
        proposal_payload=payload,
    )
    REGISTRY.activate_type_markers(tenant_id, resolved_type, tuple(resolved_markers))
    if status == "draft_extract":
        REGISTRY.mark_extractable(tenant_id, resolved_type, True)
        for field in pack["element_contract"]["fields"]:
            regex = field.get("regex")
            if isinstance(regex, str) and regex:
                REGISTRY.activate_cell_patterns(tenant_id, resolved_type, field["field_id"], (regex,))
                REGISTRY.activate_field_patterns(tenant_id, field["field_id"], (regex,))
    persist_current_overlays(pool, tenant_id)
    hydrate_tenant_overlays(pool, tenant_id)
    repo.complete_onboarding(
        run_id=run_id,
        tenant_id=tenant_id,
        event_type="TYPE_ONBOARDING_APPROVED",
        payload={**payload, "fields_count": len(pack["schema"]["fields"]), "proposal_sha256": _sha(payload)},
        status="COMPLETED",
        current_node="onboarding_approved",
    )
    return {
        "action": "approve",
        "status": "COMPLETED",
        "type_id": resolved_type,
        "display_name": resolved_name,
        "tenant_status": status,
        "fields_count": len(pack["schema"]["fields"]),
        "human_registered": True,
        "runtime_mutation": "tenant_taxonomy",
    }

"""Hydrate in-process overlay registry from durable tenant onboarding rows."""

from __future__ import annotations

from typing import Any

from psycopg_pool import ConnectionPool

from idp_platform.learning.overlays import REGISTRY
from idp_platform.storage.tenant_type_repository import TenantTypeRepository


def apply_overlay_snapshot(tenant_id: str, snapshot: dict[str, Any], *, extractable: tuple[str, ...] = ()) -> None:
    REGISTRY.reset(tenant_id)
    for type_id, markers in (snapshot.get("markers") or {}).items():
        REGISTRY.activate_type_markers(tenant_id, type_id, tuple(markers))
    for field_id, patterns in (snapshot.get("field_patterns") or {}).items():
        REGISTRY.activate_field_patterns(tenant_id, field_id, tuple(patterns))
    for key, patterns in (snapshot.get("cell_patterns") or {}).items():
        if "/" not in str(key):
            continue
        type_id, field_id = str(key).split("/", 1)
        REGISTRY.activate_cell_patterns(tenant_id, type_id, field_id, tuple(patterns))
    for type_id in extractable:
        REGISTRY.mark_extractable(tenant_id, type_id, True)


def persist_current_overlays(pool: ConnectionPool, tenant_id: str) -> None:
    repo = TenantTypeRepository(pool)
    snap = REGISTRY.snapshot(tenant_id)
    repo.save_overlays(
        tenant_id,
        markers=snap.get("markers") or {},
        field_patterns=snap.get("field_patterns") or {},
        cell_patterns=snap.get("cell_patterns") or {},
    )


def hydrate_tenant_overlays(pool: ConnectionPool, tenant_id: str | None) -> None:
    if not tenant_id:
        return
    repo = TenantTypeRepository(pool)
    snapshot = repo.load_overlays(tenant_id)
    extractable = tuple(
        row["type_id"] for row in repo.list_types(tenant_id) if row["status"] == "draft_extract"
    )
    apply_overlay_snapshot(tenant_id, snapshot, extractable=extractable)
    for row in repo.list_types(tenant_id):
        markers = tuple(row.get("markers") or ())
        if markers:
            REGISTRY.activate_type_markers(tenant_id, row["type_id"], markers)
        if row["status"] == "draft_extract":
            REGISTRY.mark_extractable(tenant_id, row["type_id"], True)

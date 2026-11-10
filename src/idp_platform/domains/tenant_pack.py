"""Runtime bindings for tenant-onboarded document types (no platform pack files)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from idp_platform.contracts.base import (
    ElementCellSnapshotRef,
    ElementSkillSnapshotRef,
    TypeSnapshotRef,
)
from idp_platform.contracts.domain import ElementContract, RetryPolicy
from idp_platform.domains.registry import DomainBinding, resolve_element_skill_snapshot
from idp_platform.evaluation.routing import RoutingProfile
from idp_platform.storage.tenant_type_repository import TenantTypeRepository


def _digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def make_tenant_binding(row: dict[str, Any]) -> DomainBinding:
    contract: ElementContract = {
        "contract_version": "1",
        "fields": list((row["element_contract_json"] or {}).get("fields") or []),
    }
    return DomainBinding(
        row["sector_id"],
        row["type_id"],
        row.get("version") or "v1",
        "declarative.fixture.v1",
        f"tenant-onboarded-{row['type_id']}-v1",
        "fixture-v1",
        "declarative-fixture-v1",
        "fixture_parse_artifact.json",
        "fixture_expected_extraction.json",
        "retry_policy.json",
        "element_contract.json",
        runtime_schema=dict(row["schema_json"]),
        runtime_element_contract=contract,
        runtime_retry_policy=dict(row["retry_policy_json"]),
        runtime_routing_profile=dict(row["routing_profile_json"]),
        runtime_cells=dict(row.get("cells_json") or {}),
    )


def tenant_type_snapshot(row: dict[str, Any]) -> TypeSnapshotRef:
    return TypeSnapshotRef(
        row["sector_id"],
        row["type_id"],
        row.get("version") or "v1",
        _digest({"schema": row["schema_json"], "contract": row["element_contract_json"]}),
    )


def tenant_retry_policy(row: dict[str, Any]) -> RetryPolicy:
    policy = dict(row["retry_policy_json"])
    return {
        "policy_version": str(policy.get("policy_version") or "1"),
        "default_max_attempts": int(policy.get("default_max_attempts") or 1),
        "field_max_attempts": dict(policy.get("field_max_attempts") or {}),
    }


def tenant_routing_profile(row: dict[str, Any]) -> RoutingProfile:
    profile = dict(row["routing_profile_json"])
    classes = profile.get("field_consequence_class") or {}
    return RoutingProfile(
        str(profile.get("profile_version") or "1"),
        int(profile.get("baseline_tier") or 0),
        int(profile.get("max_document_budget_units") or 0),
        tuple(sorted((str(key), str(value)) for key, value in classes.items())),
    )


def tenant_element_snapshot_refs(
    row: dict[str, Any],
) -> tuple[tuple[ElementSkillSnapshotRef, ...], tuple[ElementCellSnapshotRef, ...]]:
    contract = row["element_contract_json"] or {}
    kinds: list[str] = []
    for field in contract.get("fields") or []:
        kind = field.get("kind")
        if isinstance(kind, str) and kind not in kinds:
            kinds.append(kind)
    cells = row.get("cells_json") or {}
    for kind in cells:
        if kind not in kinds:
            kinds.append(kind)
    if not kinds:
        kinds = ["Text"]
    skills: list[ElementSkillSnapshotRef] = []
    cell_refs: list[ElementCellSnapshotRef] = []
    for kind in kinds:
        skills.append(resolve_element_skill_snapshot(kind))
        payload = cells.get(kind) or {"element_kind": kind, "document_type_id": row["type_id"]}
        cell_refs.append(ElementCellSnapshotRef(kind, "scaffold-v1", _digest(payload)))
    return tuple(skills), tuple(cell_refs)


def load_tenant_runtime(pool: Any, tenant_id: str, type_id: str) -> dict[str, Any] | None:
    return TenantTypeRepository(pool).get(tenant_id, type_id)

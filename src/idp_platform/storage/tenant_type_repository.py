"""Persist tenant-onboarded document types and learning overlays."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool


def _sha(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


class TenantTypeRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def get(self, tenant_id: str, type_id: str) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                """SELECT tenant_id, type_id, display_name, sector_id, version, status, markers,
                          schema_json, element_contract_json, retry_policy_json, routing_profile_json,
                          cells_json, source_run_id, approved_by, approved_at, proposal_sha256
                   FROM tenant_document_types WHERE tenant_id=%s AND type_id=%s""",
                (tenant_id, type_id),
            ).fetchone()
        return dict(row) if row else None

    def list_types(self, tenant_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """SELECT type_id, display_name, sector_id, version, status, markers, approved_at, source_run_id
                   FROM tenant_document_types WHERE tenant_id=%s ORDER BY approved_at DESC""",
                (tenant_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def upsert(
        self,
        *,
        tenant_id: str,
        type_id: str,
        display_name: str,
        sector_id: str,
        version: str,
        status: str,
        markers: list[str],
        schema_json: dict[str, Any],
        element_contract_json: dict[str, Any],
        retry_policy_json: dict[str, Any],
        routing_profile_json: dict[str, Any],
        cells_json: dict[str, Any],
        source_run_id: UUID | None,
        approved_by: str,
        proposal_payload: dict[str, Any],
    ) -> dict[str, Any]:
        digest = _sha(proposal_payload)
        with self.pool.connection() as conn, conn.transaction():
            conn.execute(
                """INSERT INTO tenant_document_types(
                       tenant_id, type_id, display_name, sector_id, version, status, markers,
                       schema_json, element_contract_json, retry_policy_json, routing_profile_json,
                       cells_json, source_run_id, approved_by, proposal_sha256)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (tenant_id, type_id) DO UPDATE SET
                       display_name=EXCLUDED.display_name,
                       sector_id=EXCLUDED.sector_id,
                       version=EXCLUDED.version,
                       status=EXCLUDED.status,
                       markers=EXCLUDED.markers,
                       schema_json=EXCLUDED.schema_json,
                       element_contract_json=EXCLUDED.element_contract_json,
                       retry_policy_json=EXCLUDED.retry_policy_json,
                       routing_profile_json=EXCLUDED.routing_profile_json,
                       cells_json=EXCLUDED.cells_json,
                       source_run_id=EXCLUDED.source_run_id,
                       approved_by=EXCLUDED.approved_by,
                       approved_at=now(),
                       proposal_sha256=EXCLUDED.proposal_sha256""",
                (
                    tenant_id, type_id, display_name, sector_id, version, status, Jsonb(markers),
                    Jsonb(schema_json), Jsonb(element_contract_json), Jsonb(retry_policy_json),
                    Jsonb(routing_profile_json), Jsonb(cells_json), source_run_id, approved_by, digest,
                ),
            )
        row = self.get(tenant_id, type_id)
        assert row is not None
        return row

    def load_overlays(self, tenant_id: str) -> dict[str, Any]:
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT markers, field_patterns, cell_patterns FROM tenant_learning_overlays WHERE tenant_id=%s",
                (tenant_id,),
            ).fetchone()
        if row is None:
            return {"markers": {}, "field_patterns": {}, "cell_patterns": {}}
        return {
            "markers": dict(row["markers"] or {}),
            "field_patterns": dict(row["field_patterns"] or {}),
            "cell_patterns": dict(row["cell_patterns"] or {}),
        }

    def save_overlays(
        self,
        tenant_id: str,
        *,
        markers: dict[str, list[str]] | dict[str, tuple[str, ...]],
        field_patterns: dict[str, list[str]] | dict[str, tuple[str, ...]],
        cell_patterns: dict[str, list[str]] | dict[str, tuple[str, ...]],
    ) -> None:
        payload = {
            "markers": {key: list(value) for key, value in markers.items()},
            "field_patterns": {key: list(value) for key, value in field_patterns.items()},
            "cell_patterns": {key: list(value) for key, value in cell_patterns.items()},
        }
        with self.pool.connection() as conn, conn.transaction():
            conn.execute(
                """INSERT INTO tenant_learning_overlays(tenant_id, markers, field_patterns, cell_patterns)
                   VALUES (%s,%s,%s,%s)
                   ON CONFLICT (tenant_id) DO UPDATE SET
                       markers=EXCLUDED.markers,
                       field_patterns=EXCLUDED.field_patterns,
                       cell_patterns=EXCLUDED.cell_patterns,
                       updated_at=now()""",
                (tenant_id, Jsonb(payload["markers"]), Jsonb(payload["field_patterns"]), Jsonb(payload["cell_patterns"])),
            )

    def complete_onboarding(
        self,
        *,
        run_id: UUID,
        tenant_id: str,
        event_type: str,
        payload: dict[str, Any],
        status: str,
        current_node: str | None,
    ) -> None:
        with self.pool.connection() as conn, conn.transaction():
            run = conn.execute(
                "SELECT status FROM package_runs WHERE run_id=%s AND tenant_id=%s FOR UPDATE",
                (run_id, tenant_id),
            ).fetchone()
            if run is None:
                raise LookupError("Package not found")
            conn.execute(
                "INSERT INTO execution_events(run_id, event_type, payload) VALUES (%s,%s,%s)",
                (run_id, event_type, Jsonb(payload)),
            )
            conn.execute(
                "UPDATE package_runs SET status=%s, current_node=%s, updated_at=now() WHERE run_id=%s",
                (status, current_node, run_id),
            )

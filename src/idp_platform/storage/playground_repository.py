"""Read-only, tenant-scoped queries that back the local playground.

Nothing here mutates state. Every query is bound to the caller's tenant (taken
from a validated token) except evaluation records, which are platform-level and
therefore exposed only to administrators by the API layer.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from psycopg_pool import ConnectionPool

from idp_platform.evaluation.routing import canonical_routing_profile_dict

# Pins shown to operators. The full execution context can be large, so only the
# identity of each pinned component is returned, never the component bodies.
_PIN_KEYS = (
    "graph_version", "graph_artifact_digest", "langgraph_version", "state_schema_version",
    "rules_version", "model_registry_version", "prompt_builder_version",
)


def summarize_pins(context: dict[str, Any]) -> dict[str, Any]:
    pins: dict[str, Any] = {key: context.get(key) for key in _PIN_KEYS}
    snapshot = context.get("type_snapshot") or {}
    pins["type_snapshot"] = {
        key: snapshot.get(key) for key in ("sector_id", "document_type_id", "version", "digest")
    }
    routing = context.get("routing_profile")
    if isinstance(routing, dict):
        canonical = canonical_routing_profile_dict(routing)
        body = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        pins["routing_profile"] = {
            **{key: routing.get(key) for key in ("profile_version", "baseline_tier", "max_document_budget_units")},
            "digest": hashlib.sha256(body.encode()).hexdigest(),
        }
    for key in ("element_skill_snapshots", "element_cell_snapshots"):
        pins[key] = [
            {name: value for name, value in item.items() if isinstance(value, (str, int))}
            for item in (context.get(key) or []) if isinstance(item, dict)
        ]
    return pins


class PlaygroundRepository:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def list_runs(self, tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 200))
        with self.pool.connection() as conn:
            return list(conn.execute(
                # One statement: reason-code counts per run come from a correlated aggregate, not per-row queries.
                "SELECT r.run_id,r.status,r.current_node,r.sector_id,r.document_type_id,r.type_version,"
                "r.created_at,r.updated_at,"
                "COALESCE((SELECT jsonb_object_agg(x.reason_code,x.n) FROM ("
                "SELECT d.reason_code, count(*) AS n FROM field_review_decisions d "
                "JOIN field_occurrences o ON o.occurrence_id=d.occurrence_id "
                "WHERE o.run_id=r.run_id AND d.tenant_id=r.tenant_id GROUP BY d.reason_code) x),'{}'::jsonb) AS reason_counts "
                "FROM package_runs r WHERE r.tenant_id=%s ORDER BY r.created_at DESC,r.run_id LIMIT %s",
                (tenant_id, limit),
            ).fetchall())

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(
                "SELECT run_id,status,current_node,sector_id,document_type_id,type_version,type_digest,"
                "source_artifact,execution_context,created_at,updated_at "
                "FROM package_runs WHERE tenant_id=%s AND run_id=%s",
                (tenant_id, run_id),
            ).fetchone()

    def manifest_reference(self, run_id: UUID) -> dict[str, str] | None:
        """Latest recorded manifest artifact for a run, from the append-only event log."""
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT payload FROM execution_events WHERE run_id=%s "
                "AND payload ? 'manifest_artifact_id' AND payload ? 'manifest_sha256' "
                "ORDER BY event_id DESC LIMIT 1",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        payload = row["payload"]
        return {"artifact_id": payload["manifest_artifact_id"], "sha256": payload["manifest_sha256"]}

    def parse_reference(self, run_id: UUID) -> dict[str, str] | None:
        """Canonical parse artifact persisted from sandbox output, from the append-only event log."""
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT payload FROM execution_events WHERE run_id=%s AND event_type='PARSE_ARTIFACT_RECORDED' "
                "ORDER BY event_id DESC LIMIT 1", (run_id,)).fetchone()
        if row is None:
            return None
        p = row["payload"]
        return {"artifact_id": p["parse_artifact_id"], "sha256": p["parse_artifact_sha256"],
                "source_artifact_sha256": p["source_artifact_sha256"]}

    def packet_links(self, tenant_id: str, run_id: UUID) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return list(conn.execute(
                "SELECT d.packet_id,d.packet_document_id,d.document_type_id,d.status "
                "FROM packet_documents d JOIN packet_runs p ON p.packet_id=d.packet_id "
                "WHERE p.tenant_id=%s AND d.run_id=%s ORDER BY d.created_at",
                (tenant_id, run_id),
            ).fetchall())

    def list_packets(self, tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 200))
        with self.pool.connection() as conn:
            return list(conn.execute(
                "SELECT packet_id,sector_id,packet_type_id,packet_version,status,created_at,updated_at "
                "FROM packet_runs WHERE tenant_id=%s ORDER BY created_at DESC,packet_id LIMIT %s",
                (tenant_id, limit),
            ).fetchall())

    def list_evaluations(self, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 200))
        with self.pool.connection() as conn:
            return list(conn.execute(
                "SELECT evaluation_id,suite_id,route,manifest_sha256,metrics,created_at "
                "FROM evaluation_runs ORDER BY created_at DESC,evaluation_id LIMIT %s",
                (limit,),
            ).fetchall())

    def document_stage_summary(self, tenant_id: str, run_id: UUID) -> list[dict[str, Any]]:
        """Latest recorded stage result per packet document linked to this run (read-only)."""
        with self.pool.connection() as conn:
            packet_rows = list(conn.execute(
                """SELECT DISTINCT ON (s.packet_document_id, s.stage) s.packet_document_id,s.stage,s.disposition,
                          s.document_type_id,s.reason_code,s.recorded_at
                   FROM document_stage_records s
                   JOIN packet_documents d ON d.packet_document_id=s.packet_document_id
                   JOIN packet_runs p ON p.packet_id=d.packet_id
                   WHERE p.tenant_id=%s AND d.run_id=%s
                   ORDER BY s.packet_document_id, s.stage, s.sequence DESC""", (tenant_id, run_id)).fetchall())
            if packet_rows:
                return packet_rows
            run = conn.execute(
                "SELECT 1 FROM package_runs WHERE tenant_id=%s AND run_id=%s", (tenant_id, run_id)
            ).fetchone()
            if run is None:
                return []
            events = conn.execute(
                """SELECT event_type,payload,occurred_at FROM execution_events
                   WHERE run_id=%s AND event_type IN ('WORKER_CLASSIFICATION_RECORDED','WORKER_SEGMENTATION_RECORDED')
                   ORDER BY event_id""",
                (run_id,),
            ).fetchall()
        derived: list[dict[str, Any]] = []
        for row in events:
            payload = row["payload"]
            stage = "CLASSIFICATION" if row["event_type"] == "WORKER_CLASSIFICATION_RECORDED" else "SEGMENTATION"
            derived.append(
                {
                    "packet_document_id": None,
                    "stage": stage,
                    "disposition": payload.get("disposition"),
                    "document_type_id": payload.get("document_type_id"),
                    "reason_code": payload.get("reason_code"),
                    "recorded_at": row["occurred_at"],
                }
            )
        return derived

    def onboarding_loop(self, run_id: UUID) -> dict[str, Any]:
        with self.pool.connection() as conn:
            events = conn.execute(
                """SELECT event_type,payload,occurred_at FROM execution_events
                   WHERE run_id=%s AND event_type IN (
                       'TYPE_ONBOARDING_PROPOSED','BEST_EFFORT_EXTRACTION_RECORDED','INTAKE_STAGE_REVIEW_REQUIRED',
                       'TYPE_ONBOARDING_APPROVED','TYPE_ONBOARDING_REJECTED'
                   )
                   ORDER BY event_id""",
                (run_id,),
            ).fetchall()
        proposal = None
        best_effort = None
        parked = False
        approved = None
        rejected = False
        for row in events:
            payload = dict(row["payload"] or {})
            payload["recorded_at"] = row["occurred_at"]
            if row["event_type"] == "TYPE_ONBOARDING_PROPOSED":
                proposal = payload
            elif row["event_type"] == "BEST_EFFORT_EXTRACTION_RECORDED":
                best_effort = payload
            elif row["event_type"] == "INTAKE_STAGE_REVIEW_REQUIRED":
                parked = True
            elif row["event_type"] == "TYPE_ONBOARDING_APPROVED":
                approved = payload
            elif row["event_type"] == "TYPE_ONBOARDING_REJECTED":
                rejected = True
        return {
            "proposal": proposal,
            "best_effort_extraction": best_effort,
            "parked_for_review": parked and not approved and not rejected,
            "auto_registered": False,
            "human_registered": bool(approved),
            "schema_confirmed": bool(approved),
            "decision": approved or ({"action": "reject"} if rejected else None),
        }

    def list_onboarding_proposals(self, tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """SELECT r.run_id, r.status, e.payload, e.occurred_at
                   FROM execution_events e
                   JOIN package_runs r ON r.run_id = e.run_id
                   WHERE r.tenant_id=%s AND e.event_type='TYPE_ONBOARDING_PROPOSED'
                   ORDER BY e.event_id DESC
                   LIMIT %s""",
                (tenant_id, limit),
            ).fetchall()
        items = []
        for row in rows:
            payload = dict(row["payload"] or {})
            items.append({
                "run_id": str(row["run_id"]),
                "status": row["status"],
                "proposed_type_id": payload.get("proposed_type_id"),
                "reason_code": payload.get("reason_code"),
                "disposition": payload.get("disposition"),
                "salient_terms": payload.get("salient_terms") or [],
                "runtime_mutation": payload.get("runtime_mutation") or "none",
                "recorded_at": row["occurred_at"],
            })
        return items

    def packet_document(self, tenant_id: str, packet_id: UUID, packet_document_id: UUID) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(
                """SELECT d.packet_document_id,d.packet_id,d.run_id,d.source_artifact,d.original_pages,r.sector_id
                   FROM packet_documents d JOIN packet_runs p ON p.packet_id=d.packet_id
                   JOIN package_runs r ON r.run_id=d.run_id
                   WHERE p.tenant_id=%s AND d.packet_id=%s AND d.packet_document_id=%s""",
                (tenant_id, packet_id, packet_document_id)).fetchone()

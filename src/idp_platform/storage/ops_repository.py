"""Operational records: retention policies, tamper-evident audit export, recovery/retention reports (M5.6).

Everything is read-only except appending retention policy records. The audit export
contains governance records only; it never includes document values or artifact bytes.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterator

from psycopg_pool import ConnectionPool

RECORD_CLASSES = ("ARTIFACTS", "AUDIT", "EVIDENCE", "ROUTING", "RUN_EVENTS")
# table -> ordering column; every table has tenant_id.
AUDIT_TABLES = (
    ("releases", "created_at"), ("release_evaluations", "created_at"), ("release_approvals", "created_at"),
    ("release_events", "event_id"), ("routing_decisions", "created_at"), ("tripwire_events", "tripwire_id"),
    ("learning_freezes", "freeze_id"), ("retention_policies", "policy_id"),
    ("improvement_ledger_entries", "created_at"),
)
_ELIGIBILITY = {
    "ARTIFACTS": "SELECT count(*) AS n FROM package_runs WHERE tenant_id=%s AND created_at < now() - make_interval(days => %s)",
    "AUDIT": "SELECT count(*) AS n FROM release_events WHERE tenant_id=%s AND created_at < now() - make_interval(days => %s)",
    "EVIDENCE": "SELECT count(*) AS n FROM field_occurrences WHERE tenant_id=%s AND created_at < now() - make_interval(days => %s)",
    "ROUTING": "SELECT count(*) AS n FROM routing_decisions WHERE tenant_id=%s AND created_at < now() - make_interval(days => %s)",
    "RUN_EVENTS": "SELECT count(*) AS n FROM execution_events e JOIN package_runs p ON p.run_id=e.run_id "
                  "WHERE p.tenant_id=%s AND e.occurred_at < now() - make_interval(days => %s)",
}


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def chain_audit_lines(records: Iterator[tuple[str, dict[str, Any]]]) -> list[str]:
    """Hash-chain records so any edit, removal or reordering is detectable."""
    previous = "0" * 64
    lines: list[str] = []
    for sequence, (table, record) in enumerate(records, start=1):
        body = {"seq": sequence, "table": table, "record": record, "prev_sha256": previous}
        previous = hashlib.sha256(_canonical(body).encode()).hexdigest()
        lines.append(_canonical({**body, "sha256": previous}))
    lines.append(_canonical({"trailer": True, "count": len(lines), "head_sha256": previous}))
    return lines


def verify_audit_chain(lines: list[str]) -> bool:
    previous, count = "0" * 64, 0
    for raw in lines[:-1]:
        entry = json.loads(raw)
        claimed = entry.pop("sha256")
        if entry["prev_sha256"] != previous or entry["seq"] != count + 1:
            return False
        if hashlib.sha256(_canonical(entry).encode()).hexdigest() != claimed:
            return False
        previous, count = claimed, count + 1
    trailer = json.loads(lines[-1])
    return bool(trailer.get("trailer")) and trailer["count"] == count and trailer["head_sha256"] == previous


class OpsRepository:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def set_retention(self, tenant_id: str, *, record_class: str, retention_days: int, legal_hold: bool,
                      set_by: str, reason: str) -> dict[str, Any]:
        if record_class not in RECORD_CLASSES:
            raise ValueError("Unknown record class")
        with self.pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO retention_policies(tenant_id,record_class,retention_days,legal_hold,set_by,reason) "
                "VALUES (%s,%s,%s,%s,%s,%s) RETURNING policy_id", (tenant_id, record_class, retention_days, legal_hold, set_by, reason)
            ).fetchone()
            return {"policy_id": row["policy_id"], "record_class": record_class, "retention_days": retention_days,
                    "legal_hold": legal_hold}

    def effective_retention(self, tenant_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return list(conn.execute(
                """SELECT DISTINCT ON (record_class) policy_id,record_class,retention_days,legal_hold,set_by,reason,created_at
                   FROM retention_policies WHERE tenant_id=%s ORDER BY record_class, policy_id DESC""", (tenant_id,)).fetchall())

    def retention_report(self, tenant_id: str) -> list[dict[str, Any]]:
        """Report-only: counts records past their window. No operation deletes anything."""
        report = []
        with self.pool.connection() as conn:
            for policy in self.effective_retention(tenant_id):
                past = conn.execute(_ELIGIBILITY[policy["record_class"]], (tenant_id, policy["retention_days"])).fetchone()["n"]
                report.append({"record_class": policy["record_class"], "retention_days": policy["retention_days"],
                               "legal_hold": policy["legal_hold"], "past_window": past,
                               "purge_eligible": 0 if policy["legal_hold"] else past, "action": "report_only"})
        return report

    def audit_export(self, tenant_id: str) -> list[str]:
        def records() -> Iterator[tuple[str, dict[str, Any]]]:
            with self.pool.connection() as conn:
                for table, order in AUDIT_TABLES:
                    rows = conn.execute(
                        f"SELECT row_to_json(t) AS r FROM {table} t WHERE tenant_id=%s ORDER BY {order}, t::text", (tenant_id,)).fetchall()
                    for row in rows:
                        yield table, row["r"]
        return chain_audit_lines(records())

    def recovery_report(self, tenant_id: str | None = None, *, stale_minutes: int = 10) -> dict[str, Any]:
        """Read-only: runs and outbox rows that need an operator's attention."""
        with self.pool.connection() as conn:
            scope, args = ("WHERE p.tenant_id=%s AND", [tenant_id]) if tenant_id else ("WHERE", [])
            stuck = conn.execute(
                f"""SELECT p.run_id,p.tenant_id,p.status,p.current_node,p.updated_at,l.expires_at AS lease_expires_at
                    FROM package_runs p LEFT JOIN execution_leases l ON l.run_id=p.run_id
                    {scope} p.status IN ('PENDING','RUNNING')
                      AND p.updated_at < now() - make_interval(mins => %s)
                      AND (l.expires_at IS NULL OR l.expires_at < now())
                    ORDER BY p.updated_at""", (*args, stale_minutes)).fetchall()
            outbox = conn.execute(
                """SELECT event_id,aggregate_type,aggregate_id,event_type,attempts,created_at FROM outbox_events
                   WHERE published_at IS NULL AND created_at < now() - make_interval(mins => %s)
                     AND (claimed_until IS NULL OR claimed_until < now()) ORDER BY created_at LIMIT 200""",
                (stale_minutes,)).fetchall()
            if tenant_id:  # outbox rows carry no tenant; show only aggregates belonging to the tenant
                owned = {row["run_id"] for row in conn.execute("SELECT run_id FROM package_runs WHERE tenant_id=%s", (tenant_id,)).fetchall()}
                outbox = [row for row in outbox if row["aggregate_id"] in owned]
            return {"stale_runs": stuck, "unpublished_outbox": outbox,
                    "guidance": "Stale runs are re-leased by `idp worker`; run it to recover. Nothing here mutates state."}

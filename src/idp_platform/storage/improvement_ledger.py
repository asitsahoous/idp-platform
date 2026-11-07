"""Append-only improvement ledger for governed learning and promotion visibility."""
from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool


class ImprovementLedger:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def record(
        self,
        tenant_id: str,
        *,
        entry_kind: str,
        aggregate_type: str,
        aggregate_id: UUID,
        summary: dict[str, Any],
    ) -> UUID:
        entry_id = uuid4()
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO improvement_ledger_entries(
                       entry_id,tenant_id,entry_kind,aggregate_type,aggregate_id,summary)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (entry_id, tenant_id, entry_kind, aggregate_type, aggregate_id, Jsonb(summary)),
            )
        return entry_id

    def list_entries(self, tenant_id: str, limit: int = 100) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 500))
        with self.pool.connection() as conn:
            return list(
                conn.execute(
                    """SELECT entry_id,entry_kind,aggregate_type,aggregate_id,summary,created_at
                       FROM improvement_ledger_entries WHERE tenant_id=%s
                       ORDER BY created_at DESC,entry_id DESC LIMIT %s""",
                    (tenant_id, limit),
                ).fetchall()
            )

"""Tenant-scoped, append-only L1 escalation hints (subtractive only)."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.storage.improvement_ledger import ImprovementLedger

HINT_KIND = "ESCALATE"
MIN_HINT_SAMPLES = 2
MIN_HINT_CORRECTION_RATE = 0.5
MAX_HINT_FIELD_SHARE = 0.4
FALSE_ESCALATION_ACCEPT_RATE = 0.5
_CORRECTING = {"CORRECT", "MISSING", "AMBIGUOUS", "UNSUPPORTED"}
HINT_ERROR_SUFFIX = "memory hint escalated this field"


def _sha(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


EMPTY_HINT_CATALOG_SHA256 = _sha([])


@dataclass(frozen=True, slots=True)
class HintCatalog:
    digest: str
    entries: list[dict[str, Any]]
    hint_set_ids: list[UUID]


class HintRepository:
    def __init__(self, pool: ConnectionPool, ledger: ImprovementLedger | None = None):
        self.pool = pool
        self.ledger = ledger

    def mine(self, tenant_id: str, generated_by: str) -> list[dict[str, Any]]:
        """Append snapshots for cells that meet the escalation support bar."""
        with self.pool.connection() as conn, conn.transaction():
            rows = conn.execute(
                """SELECT DISTINCT ON (d.occurrence_id)
                       d.field_decision_id, d.action, d.reason_code, o.element_type, o.field_id,
                       p.document_type_id, p.type_digest,
                       COALESCE(NULLIF(o.provenance->>'layout_signature',''), 'unspecified') AS layout_signature,
                       COALESCE(NULLIF(p.source_artifact->>'media_type',''), 'unspecified') AS source_family,
                       COALESCE(o.provenance->>'hinted','false') AS hinted,
                       (SELECT j.status FROM field_adjudications j
                        WHERE j.field_decision_id=d.field_decision_id
                        ORDER BY j.created_at DESC, j.adjudication_id DESC LIMIT 1) AS adjudication
                   FROM field_review_decisions d
                   JOIN field_occurrences o ON o.occurrence_id=d.occurrence_id AND o.tenant_id=d.tenant_id
                   JOIN package_runs p ON p.run_id=o.run_id AND p.tenant_id=o.tenant_id
                   WHERE d.tenant_id=%s
                   ORDER BY d.occurrence_id, d.created_at DESC, d.field_decision_id""",
                (tenant_id,),
            ).fetchall()
            cells: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
            type_field_counts: dict[str, set[str]] = defaultdict(set)
            for row in rows:
                type_field_counts[row["document_type_id"]].add(row["field_id"])
                if row["hinted"] == "true":
                    continue
                if row["adjudication"] not in {"GOLD", "REVIEWED"}:
                    continue
                if row["reason_code"] == "UNSURE" or row["action"] == "ESCALATE":
                    continue
                if row["layout_signature"] == "unspecified":
                    continue
                key = (
                    row["document_type_id"], row["type_digest"], row["field_id"],
                    row["element_type"], row["layout_signature"], row["source_family"],
                )
                cells[key].append(row)
            ranked: list[tuple[tuple, list[dict[str, Any]], int, float]] = []
            for key, members in cells.items():
                corrections = sum(1 for m in members if m["action"] in _CORRECTING)
                rate = corrections / len(members)
                if len(members) < MIN_HINT_SAMPLES or rate < MIN_HINT_CORRECTION_RATE:
                    continue
                ranked.append((key, members, len(members), rate))
            ranked.sort(key=lambda item: (-item[3], -item[2], item[0][2]))
            allowed_ids: set[tuple[str, str]] = set()
            per_type: dict[str, int] = defaultdict(int)
            results = []
            for key, members, samples, rate in ranked:
                doc_type = key[0]
                field_n = max(len(type_field_counts[doc_type]), 1)
                cap = max(1, int(field_n * MAX_HINT_FIELD_SHARE))
                type_field_key = (doc_type, key[2])
                if type_field_key not in allowed_ids:
                    if per_type[doc_type] >= cap:
                        continue
                    allowed_ids.add(type_field_key)
                    per_type[doc_type] += 1
                decision_ids = sorted(str(m["field_decision_id"]) for m in members)
                body = {
                    "document_type_id": key[0], "type_digest": key[1], "field_id": key[2],
                    "element_type": key[3], "layout_signature": key[4], "source_family": key[5],
                    "hint_kind": HINT_KIND, "support_count": samples, "correction_rate": round(rate, 4),
                    "source_decision_ids": decision_ids,
                }
                digest = _sha(body)
                inserted = conn.execute(
                    """INSERT INTO hint_sets(hint_set_id,tenant_id,document_type_id,type_digest,field_id,element_type,
                           layout_signature,source_family,hint_kind,support_count,correction_rate,source_decision_ids,
                           hint_sha256,generated_by)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (tenant_id,hint_sha256) DO NOTHING RETURNING hint_set_id""",
                    (uuid4(), tenant_id, body["document_type_id"], body["type_digest"], body["field_id"],
                     body["element_type"], body["layout_signature"], body["source_family"], HINT_KIND,
                     samples, body["correction_rate"], Jsonb(decision_ids), digest, generated_by),
                ).fetchone()
                existing = inserted or conn.execute(
                    "SELECT hint_set_id FROM hint_sets WHERE tenant_id=%s AND hint_sha256=%s",
                    (tenant_id, digest),
                ).fetchone()
                results.append({"hint_set_id": str(existing["hint_set_id"]), "created": inserted is not None,
                                "hint_sha256": digest, **{k: v for k, v in body.items() if k != "source_decision_ids"}})
            return results

    def freeze_catalog(self, tenant_id: str, document_type_id: str, type_digest: str) -> HintCatalog:
        """Snapshot active hints for this type. Empty catalogs still have a stable digest."""
        with self.pool.connection() as conn:
            rows = list(conn.execute(
                """SELECT h.hint_set_id,h.field_id,h.element_type,h.layout_signature,h.source_family,
                          h.type_digest,h.hint_kind,h.hint_sha256
                   FROM hint_sets h
                   WHERE h.tenant_id=%s AND h.document_type_id=%s AND h.type_digest=%s
                     AND NOT EXISTS (
                         SELECT 1 FROM hint_set_retirements r WHERE r.hint_set_id=h.hint_set_id
                     )
                   ORDER BY h.field_id, h.layout_signature, h.hint_set_id""",
                (tenant_id, document_type_id, type_digest),
            ).fetchall())
        entries = [
            {
                "hint_set_id": str(row["hint_set_id"]),
                "field_id": row["field_id"],
                "element_type": row["element_type"],
                "layout_signature": row["layout_signature"],
                "source_family": row["source_family"],
                "type_digest": row["type_digest"],
                "hint_kind": row["hint_kind"],
                "hint_sha256": row["hint_sha256"],
            }
            for row in rows
        ]
        return HintCatalog(
            digest=_sha(entries),
            entries=entries,
            hint_set_ids=[row["hint_set_id"] for row in rows],
        )

    def bind(self, run_id: UUID, tenant_id: str, catalog: HintCatalog, bound_by: str) -> None:
        with self.pool.connection() as conn, conn.transaction():
            inserted = conn.execute(
                """INSERT INTO hint_set_bindings(binding_id,run_id,tenant_id,catalog_sha256,catalog)
                   VALUES (%s,%s,%s,%s,%s)
                   ON CONFLICT (run_id) DO NOTHING RETURNING binding_id""",
                (uuid4(), run_id, tenant_id, catalog.digest, Jsonb(catalog.entries)),
            ).fetchone()
        if inserted is not None and self.ledger is not None and catalog.entries:
            self.ledger.record(
                tenant_id,
                entry_kind="HINT_SET_BOUND",
                aggregate_type="package_run",
                aggregate_id=run_id,
                summary={"catalog_sha256": catalog.digest, "entry_count": len(catalog.entries), "bound_by": bound_by},
            )

    def load_binding(self, run_id: UUID, tenant_id: str) -> HintCatalog:
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT catalog_sha256, catalog FROM hint_set_bindings WHERE run_id=%s AND tenant_id=%s",
                (run_id, tenant_id),
            ).fetchone()
        if row is None:
            return HintCatalog(EMPTY_HINT_CATALOG_SHA256, [], [])
        entries = list(row["catalog"] or [])
        return HintCatalog(row["catalog_sha256"], entries, [UUID(item["hint_set_id"]) for item in entries])

    def hinted_field_ids(self, catalog: HintCatalog, *, layout_signature: str, type_digest: str) -> frozenset[str]:
        return frozenset(
            entry["field_id"]
            for entry in catalog.entries
            if entry.get("layout_signature") == layout_signature
            and entry.get("type_digest") == type_digest
            and entry.get("hint_kind") == HINT_KIND
        )

    def retire(self, tenant_id: str, hint_set_id: UUID, reason_code: str, retired_by: str, detail: dict[str, Any]) -> UUID:
        retirement_id = uuid4()
        with self.pool.connection() as conn, conn.transaction():
            existing = conn.execute(
                "SELECT 1 FROM hint_set_retirements WHERE hint_set_id=%s", (hint_set_id,)
            ).fetchone()
            if existing is not None:
                return hint_set_id
            conn.execute(
                """INSERT INTO hint_set_retirements(retirement_id,hint_set_id,tenant_id,reason_code,detail,retired_by)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (retirement_id, hint_set_id, tenant_id, reason_code, Jsonb(detail), retired_by),
            )
        if self.ledger is not None:
            self.ledger.record(
                tenant_id,
                entry_kind="HINT_SET_RETIRED",
                aggregate_type="hint_set",
                aggregate_id=hint_set_id,
                summary={"reason_code": reason_code, **detail, "retired_by": retired_by},
            )
        return retirement_id

    def current_type_digests(self, tenant_id: str) -> dict[str, str]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """SELECT DISTINCT ON (document_type_id) document_type_id, type_digest
                   FROM package_runs WHERE tenant_id=%s
                   ORDER BY document_type_id, updated_at DESC""",
                (tenant_id,),
            ).fetchall()
        return {row["document_type_id"]: row["type_digest"] for row in rows}

    def evaluate_tripwires(self, tenant_id: str, *, current_type_digests: dict[str, str] | None = None, retired_by: str) -> list[dict[str, Any]]:
        """Retire sets that skew, false-escalate, or dominate the review queue."""
        actions: list[dict[str, Any]] = []
        if current_type_digests is None:
            current_type_digests = self.current_type_digests(tenant_id)
        with self.pool.connection() as conn:
            active = list(conn.execute(
                """SELECT h.* FROM hint_sets h
                   WHERE h.tenant_id=%s AND NOT EXISTS (
                       SELECT 1 FROM hint_set_retirements r WHERE r.hint_set_id=h.hint_set_id
                   )""",
                (tenant_id,),
            ).fetchall())
            hinted_share = conn.execute(
                """SELECT count(*) FILTER (WHERE COALESCE(o.provenance->>'hinted','false')='true') AS hinted,
                          count(*) AS total
                   FROM field_occurrences o WHERE o.tenant_id=%s""",
                (tenant_id,),
            ).fetchone()
            accept_rows = list(conn.execute(
                """SELECT h.hint_set_id,
                          count(*) FILTER (WHERE d.action='ACCEPT') AS accepts,
                          count(*) AS n
                   FROM hint_sets h
                   JOIN field_occurrences o ON o.tenant_id=h.tenant_id AND o.field_id=h.field_id
                     AND COALESCE(o.provenance->>'hinted','false')='true'
                     AND COALESCE(o.provenance->>'layout_signature','')=h.layout_signature
                   JOIN field_review_decisions d ON d.occurrence_id=o.occurrence_id AND d.tenant_id=o.tenant_id
                   WHERE h.tenant_id=%s
                   GROUP BY h.hint_set_id""",
                (tenant_id,),
            ).fetchall())
        accept_by_id = {row["hint_set_id"]: row for row in accept_rows}
        total = hinted_share["total"] or 0
        hinted_n = hinted_share["hinted"] or 0
        queue_hot = total > 0 and (hinted_n / total) > MAX_HINT_FIELD_SHARE
        for row in active:
            expected = current_type_digests.get(row["document_type_id"])
            if expected is not None and row["type_digest"] != expected:
                self.retire(tenant_id, row["hint_set_id"], "TYPE_DIGEST_SKEW", retired_by,
                            {"stored": row["type_digest"], "current": expected})
                actions.append({"hint_set_id": str(row["hint_set_id"]), "reason_code": "TYPE_DIGEST_SKEW"})
                continue
            stats = accept_by_id.get(row["hint_set_id"])
            if stats and stats["n"] >= MIN_HINT_SAMPLES and (stats["accepts"] / stats["n"]) >= FALSE_ESCALATION_ACCEPT_RATE:
                self.retire(tenant_id, row["hint_set_id"], "FALSE_ESCALATION", retired_by,
                            {"accepts": stats["accepts"], "n": stats["n"]})
                actions.append({"hint_set_id": str(row["hint_set_id"]), "reason_code": "FALSE_ESCALATION"})
                continue
            if queue_hot:
                self.retire(tenant_id, row["hint_set_id"], "REVIEW_QUEUE_SHARE", retired_by,
                            {"hinted": hinted_n, "total": total})
                actions.append({"hint_set_id": str(row["hint_set_id"]), "reason_code": "REVIEW_QUEUE_SHARE"})
        return actions

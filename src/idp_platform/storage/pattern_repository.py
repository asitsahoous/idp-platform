"""Tenant-scoped, append-only pattern memory and non-serving proposals (M5.3)."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound

MIN_PROPOSAL_SAMPLES = 5
MIN_CORRECTION_RATE = 0.3
_CORRECTING = {"CORRECT", "MISSING", "AMBIGUOUS", "UNSUPPORTED"}


class ProposalIneligible(ValueError):
    """The observed pattern is too weak to justify a reviewable proposal."""


def _sha(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class ProposalResult:
    proposal_id: UUID
    created: bool


class PatternMemoryRepository:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    def aggregate(self, tenant_id: str, generated_by: str) -> list[dict[str, Any]]:
        """Append one snapshot per cell whose evidence changed; identical evidence is a no-op.

        Cells group the tenant's latest decision per occurrence by
        document type x element type x layout family x source family.
        """
        with self.pool.connection() as conn, conn.transaction():
            rows = conn.execute(
                """SELECT DISTINCT ON (d.occurrence_id)
                       d.field_decision_id, d.action, d.reason_code, o.element_type, p.document_type_id,
                       COALESCE(NULLIF(o.provenance->>'layout_family',''), 'unspecified') AS layout_family,
                       COALESCE(NULLIF(p.source_artifact->>'media_type',''), 'unspecified') AS source_family,
                       EXISTS (SELECT 1 FROM field_evidence_annotations a WHERE a.field_decision_id=d.field_decision_id) AS annotated,
                       EXISTS (SELECT 1 FROM field_adjudications j WHERE j.field_decision_id=d.field_decision_id
                               AND j.status IN ('GOLD','REVIEWED')) AS adjudicated
                   FROM field_review_decisions d
                   JOIN field_occurrences o ON o.occurrence_id=d.occurrence_id AND o.tenant_id=d.tenant_id
                   JOIN package_runs p ON p.run_id=o.run_id AND p.tenant_id=o.tenant_id
                   WHERE d.tenant_id=%s
                     AND COALESCE(o.provenance->>'hinted','false') <> 'true'
                   ORDER BY d.occurrence_id, d.created_at DESC, d.field_decision_id""",
                (tenant_id,),
            ).fetchall()
            cells: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
            for row in rows:
                cells[(row["document_type_id"], row["element_type"], row["layout_family"], row["source_family"])].append(row)
            results = []
            for (doc_type, element, layout, source), members in sorted(cells.items()):
                decision_ids = sorted(str(m["field_decision_id"]) for m in members)
                body = {
                    "document_type_id": doc_type, "element_type": element, "layout_family": layout,
                    "source_family": source, "sample_count": len(members),
                    "action_counts": dict(sorted(Counter(m["action"] for m in members).items())),
                    "reason_counts": dict(sorted(Counter(m["reason_code"] for m in members).items())),
                    "annotated_count": sum(m["annotated"] for m in members),
                    "adjudicated_count": sum(m["adjudicated"] for m in members),
                    "source_decision_ids": decision_ids,
                }
                digest = _sha(body)
                snapshot_id = uuid4()
                inserted = conn.execute(
                    """INSERT INTO pattern_memory_snapshots(snapshot_id,tenant_id,document_type_id,element_type,layout_family,
                           source_family,sample_count,action_counts,reason_counts,annotated_count,adjudicated_count,
                           source_decision_ids,pattern_sha256,generated_by)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (tenant_id,pattern_sha256) DO NOTHING RETURNING snapshot_id""",
                    (snapshot_id, tenant_id, doc_type, element, layout, source, body["sample_count"],
                     Jsonb(body["action_counts"]), Jsonb(body["reason_counts"]), body["annotated_count"],
                     body["adjudicated_count"], Jsonb(decision_ids), digest, generated_by),
                ).fetchone()
                existing = inserted or conn.execute(
                    "SELECT snapshot_id FROM pattern_memory_snapshots WHERE tenant_id=%s AND pattern_sha256=%s",
                    (tenant_id, digest),
                ).fetchone()
                results.append({"snapshot_id": str(existing["snapshot_id"]), "created": inserted is not None,
                                "pattern_sha256": digest, **{k: v for k, v in body.items() if k != "source_decision_ids"}})
            return results

    def list_snapshots(self, tenant_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return list(conn.execute(
                "SELECT snapshot_id,document_type_id,element_type,layout_family,source_family,sample_count,"
                "action_counts,reason_counts,annotated_count,adjudicated_count,pattern_sha256,generated_by,created_at "
                "FROM pattern_memory_snapshots WHERE tenant_id=%s ORDER BY created_at,snapshot_id",
                (tenant_id,),
            ).fetchall())

    def propose(self, tenant_id: str, snapshot_id: UUID, *, idempotency_key: str, proposed_by: str,
                consent_state: str) -> ProposalResult:
        """Create an inert DRAFT review proposal from one stored snapshot."""
        with self.pool.connection() as conn, conn.transaction():
            snap = conn.execute(
                "SELECT * FROM pattern_memory_snapshots WHERE tenant_id=%s AND snapshot_id=%s FOR UPDATE",
                (tenant_id, snapshot_id),
            ).fetchone()
            if snap is None:
                raise PackageNotFound("Pattern snapshot not found")
            samples = snap["sample_count"]
            corrections = sum(count for action, count in snap["action_counts"].items() if action in _CORRECTING)
            rate = corrections / samples
            if samples < MIN_PROPOSAL_SAMPLES or rate < MIN_CORRECTION_RATE:
                raise ProposalIneligible(
                    f"Pattern needs at least {MIN_PROPOSAL_SAMPLES} samples and a {MIN_CORRECTION_RATE:.0%} "
                    f"correction rate (observed {samples} samples, {rate:.0%})")
            dominant = max(sorted(snap["reason_counts"]), key=lambda code: snap["reason_counts"][code])
            proposal = {
                "kind": "REVIEW_RECOMMENDATION",
                "cell": {k: snap[k] for k in ("document_type_id", "element_type", "layout_family", "source_family")},
                "observation": {"sample_count": samples, "correction_rate": round(rate, 4), "dominant_reason": dominant,
                               "action_counts": snap["action_counts"], "reason_counts": snap["reason_counts"]},
                "recommendation": (f"A human owner should review the {snap['document_type_id']}/{snap['element_type']} "
                                   f"cell for the '{snap['layout_family']}' layout; reviewers most often cited {dominant}."),
                "snapshot_sha256": snap["pattern_sha256"],
                # Structural guarantee: a proposal names no runtime artifact it could modify.
                "runtime_targets": [],
            }
            digest = _sha(proposal)
            request_digest = _sha({"snapshot_id": str(snapshot_id), "proposal_sha256": digest})
            inserted = conn.execute(
                """INSERT INTO pattern_proposals(proposal_id,tenant_id,snapshot_id,idempotency_key,request_digest,
                       proposal,proposal_sha256,consent_state,proposed_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT DO NOTHING RETURNING proposal_id""",
                (uuid4(), tenant_id, snapshot_id, idempotency_key, request_digest, Jsonb(proposal), digest,
                 consent_state, proposed_by),
            ).fetchone()
            if inserted is not None:
                return ProposalResult(inserted["proposal_id"], True)
            existing = conn.execute(
                "SELECT proposal_id,request_digest,idempotency_key FROM pattern_proposals "
                "WHERE tenant_id=%s AND (idempotency_key=%s OR snapshot_id=%s)",
                (tenant_id, idempotency_key, snapshot_id),
            ).fetchone()
            if existing["idempotency_key"] != idempotency_key or existing["request_digest"] != request_digest:
                raise IdempotencyConflict("A proposal already exists for this snapshot or key with different content")
            return ProposalResult(existing["proposal_id"], False)

    def list_proposals(self, tenant_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return list(conn.execute(
                "SELECT proposal_id,snapshot_id,status,proposal,proposal_sha256,consent_state,proposed_by,created_at "
                "FROM pattern_proposals WHERE tenant_id=%s ORDER BY created_at,proposal_id",
                (tenant_id,),
            ).fetchall())

"""Immutable release snapshots and the gated, append-only promotion lifecycle (M5.4).

A release pins its candidate, datasets and runtime configuration. Evaluation,
approval and every state change are appended records; the current state is the
latest event. No operation here can modify live runtime configuration.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from idp_platform.evaluation.calibration import build_calibration_report, verify_calibration
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound

STATES = ("DRAFT", "EVALUATED", "INCONCLUSIVE", "APPROVED", "SHADOW", "CANARY", "ACTIVE", "ROLLED_BACK", "DEMOTED")
TERMINAL = {"ROLLED_BACK", "DEMOTED"}
SERVING = {"SHADOW", "CANARY", "ACTIVE"}
# Allowed state graph. EVALUATED/INCONCLUSIVE/APPROVED are reachable only through
# their dedicated gated operations, never through the generic transition call.
TRANSITIONS = {
    "DRAFT": {"EVALUATED", "INCONCLUSIVE", "DEMOTED"},
    "INCONCLUSIVE": {"EVALUATED", "INCONCLUSIVE", "DEMOTED"},
    "EVALUATED": {"APPROVED", "DEMOTED"},
    "APPROVED": {"SHADOW", "ROLLED_BACK", "DEMOTED"},
    "SHADOW": {"CANARY", "ROLLED_BACK", "DEMOTED"},
    "CANARY": {"ACTIVE", "ROLLED_BACK", "DEMOTED"},
    "ACTIVE": {"ROLLED_BACK", "DEMOTED"},
    "ROLLED_BACK": set(),
    "DEMOTED": set(),
}
_GENERIC_TARGETS = SERVING | TERMINAL
_TRAINING_CONSENT = {"TENANT_TRAINING_ALLOWED", "PLATFORM_ELEMENT_TRAINING_ALLOWED"}
_HEX64 = re.compile(r"[0-9a-f]{64}")


def _min_stratum() -> int:
    """Smallest number of sealed held-out labels per document type; env-tunable, never below 1."""
    try:
        return max(1, int(os.environ.get("IDP_HELDOUT_MIN_PER_TYPE", "3")))
    except ValueError:
        return 3


class ReleaseGateDenied(ValueError):
    """A promotion gate refused the operation; the message names the failed gate."""


def _sha(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


class ReleaseRepository:
    def __init__(self, pool: ConnectionPool, *, ledger: Any | None = None):
        self.pool = pool
        self.ledger = ledger

    # ----- helpers -----------------------------------------------------
    @staticmethod
    def _state(conn: Any, release_id: UUID) -> str:
        return conn.execute(
            "SELECT to_state FROM release_events WHERE release_id=%s ORDER BY event_id DESC LIMIT 1", (release_id,)
        ).fetchone()["to_state"]

    @staticmethod
    def _lock(conn: Any, tenant_id: str, release_id: UUID) -> dict[str, Any]:
        release = conn.execute(
            "SELECT * FROM releases WHERE tenant_id=%s AND release_id=%s FOR UPDATE", (tenant_id, release_id)
        ).fetchone()
        if release is None:
            raise PackageNotFound("Release not found")
        return release

    @staticmethod
    def _append(conn: Any, release: dict[str, Any], from_state: str | None, to_state: str, actor: str,
                reason: str, detail: dict[str, Any] | None = None) -> None:
        conn.execute(
            "INSERT INTO release_events(release_id,tenant_id,from_state,to_state,actor,reason,detail) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (release["release_id"], release["tenant_id"], from_state, to_state, actor, reason, Jsonb(detail or {})),
        )

    @staticmethod
    def _frozen(conn: Any, tenant_id: str) -> bool:
        row = conn.execute(
            "SELECT action FROM learning_freezes WHERE tenant_id=%s ORDER BY freeze_id DESC LIMIT 1", (tenant_id,)
        ).fetchone()
        return bool(row and row["action"] == "FREEZE")

    @staticmethod
    def _latest_evaluation(conn: Any, release_id: UUID) -> dict[str, Any] | None:
        return conn.execute(
            "SELECT * FROM release_evaluations WHERE release_id=%s ORDER BY created_at DESC, evaluation_record_id DESC LIMIT 1",
            (release_id,),
        ).fetchone()

    @staticmethod
    def snapshot_digest(conn: Any, release: dict[str, Any], evaluation: dict[str, Any]) -> str:
        """Digest of everything the release pins; recomputed before every serving step."""
        labels = {
            row["dataset_id"]: row["label_set_sha256"] for row in conn.execute(
                "SELECT dataset_id,label_set_sha256 FROM dataset_snapshots WHERE dataset_id IN (%s,%s)",
                (release["training_dataset_id"], release["heldout_dataset_id"]),
            ).fetchall()
        }
        return _sha({
            "release_id": str(release["release_id"]), "candidate": [release["candidate_kind"], str(release["candidate_id"]), release["candidate_sha256"]],
            "candidate_consent_state": release["candidate_consent_state"],
            "training_label_set": labels.get(release["training_dataset_id"]),
            "heldout_label_set": labels.get(release["heldout_dataset_id"]),
            "runtime_config_sha256": release["runtime_config_sha256"], "model_backed": release["model_backed"],
            "evaluation": [str(evaluation["evaluation_id"]), evaluation["evaluation_manifest_sha256"],
                           evaluation["calibration_digest"], evaluation["outcome"]],
        })

    # ----- operations --------------------------------------------------
    def create(self, tenant_id: str, *, idempotency_key: str, candidate_kind: str, candidate_id: UUID,
               training_dataset_id: UUID, heldout_dataset_id: UUID, runtime_config: dict[str, Any],
               model_backed: bool, created_by: str) -> tuple[UUID, bool]:
        request_digest = _sha({
            "k": candidate_kind, "c": str(candidate_id), "t": str(training_dataset_id), "h": str(heldout_dataset_id),
            "r": runtime_config, "m": model_backed,
        })
        with self.pool.connection() as conn, conn.transaction():
            if candidate_kind == "PATTERN_PROPOSAL":
                candidate = conn.execute(
                    "SELECT proposal_sha256, consent_state FROM pattern_proposals WHERE tenant_id=%s AND proposal_id=%s",
                    (tenant_id, candidate_id)).fetchone()
            else:
                candidate = conn.execute(
                    "SELECT c.proposal_sha256, e.consent_state FROM learning_candidate_snapshots c "
                    "JOIN learning_evidence_events e ON e.evidence_id=c.evidence_id AND e.tenant_id=c.tenant_id "
                    "WHERE c.tenant_id=%s AND c.candidate_id=%s", (tenant_id, candidate_id)).fetchone()
            if candidate is None:
                raise PackageNotFound("Candidate not found")
            if candidate["consent_state"] not in _TRAINING_CONSENT:
                raise ReleaseGateDenied("Candidate lineage lacks training consent")
            datasets = {row["dataset_id"]: row for row in conn.execute(
                "SELECT dataset_id,label_ids FROM dataset_snapshots WHERE tenant_id=%s AND dataset_id IN (%s,%s)",
                (tenant_id, training_dataset_id, heldout_dataset_id)).fetchall()}
            if len(datasets) != 2:
                raise PackageNotFound("Training and held-out datasets must both exist for this tenant")
            if set(map(str, datasets[training_dataset_id]["label_ids"])) & set(map(str, datasets[heldout_dataset_id]["label_ids"])):
                raise ReleaseGateDenied("Held-out dataset overlaps the training dataset; it is not sealed")
            release_id = uuid4()
            inserted = conn.execute(
                """INSERT INTO releases(release_id,tenant_id,idempotency_key,request_digest,candidate_kind,candidate_id,
                       candidate_sha256,candidate_consent_state,training_dataset_id,heldout_dataset_id,runtime_config,
                       runtime_config_sha256,model_backed,created_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING release_id""",
                (release_id, tenant_id, idempotency_key, request_digest, candidate_kind, candidate_id,
                 candidate["proposal_sha256"], candidate["consent_state"], training_dataset_id, heldout_dataset_id,
                 Jsonb(runtime_config), _sha(runtime_config), model_backed, created_by)).fetchone()
            if inserted is None:
                existing = conn.execute(
                    "SELECT release_id,request_digest FROM releases WHERE tenant_id=%s AND idempotency_key=%s",
                    (tenant_id, idempotency_key)).fetchone()
                if existing["request_digest"] != request_digest:
                    raise IdempotencyConflict("Idempotency key was already used with a different release")
                return existing["release_id"], False
            self._append(conn, {"release_id": release_id, "tenant_id": tenant_id}, None, "DRAFT", created_by, "release snapshot created")
            created = release_id, True
        if created[1] and self.ledger is not None:
            self.ledger.record(
                tenant_id,
                entry_kind="RELEASE_CREATED",
                aggregate_type="release",
                aggregate_id=created[0],
                summary={"candidate_kind": candidate_kind, "model_backed": model_backed},
            )
        return created

    def record_evaluation(self, tenant_id: str, release_id: UUID, evaluation_id: UUID, *,
                          calibration_digest: str | None, actor: str) -> dict[str, Any]:
        """Judge a stored held-out evaluation server-side; the caller cannot assert an outcome."""
        with self.pool.connection() as conn, conn.transaction():
            release = self._lock(conn, tenant_id, release_id)
            state = self._state(conn, release_id)
            if state not in {"DRAFT", "INCONCLUSIVE"}:
                raise ReleaseGateDenied(f"A release in {state} cannot be evaluated")
            evaluation = conn.execute(
                "SELECT evaluation_id,manifest,manifest_sha256,metrics FROM evaluation_runs WHERE evaluation_id=%s",
                (evaluation_id,)).fetchone()
            if evaluation is None:
                raise PackageNotFound("Evaluation not found")
            heldout = conn.execute(
                "SELECT label_set_sha256 FROM dataset_snapshots WHERE dataset_id=%s", (release["heldout_dataset_id"],)).fetchone()
            fail, inconclusive = [], []
            if not str(evaluation["manifest"].get("suite_id", "")).startswith("held-out:"):
                inconclusive.append("evaluation_is_not_a_sealed_held_out_suite")
            metrics = evaluation["metrics"].get("metrics", evaluation["metrics"])
            escape = metrics.get("critical_escape")
            if not isinstance(escape, dict) or not isinstance(escape.get("escaped"), bool):
                inconclusive.append("critical_escape_metric_missing")
            elif escape["escaped"]:
                fail.append("critical_escape")
            if metrics.get("downstream_decision_correct") is False:
                fail.append("downstream_decision_incorrect")
            elif metrics.get("downstream_decision_correct") is not True:
                inconclusive.append("downstream_decision_metric_missing")
            strata = {row["document_type_id"]: row["n"] for row in conn.execute(
                """SELECT pr.document_type_id, count(*) AS n
                   FROM dataset_snapshots d
                   CROSS JOIN LATERAL jsonb_array_elements_text(d.label_ids) AS lid(label_id)
                   JOIN learning_labels l ON l.label_id::text = lid.label_id
                   JOIN package_runs pr ON pr.run_id = (l.lineage->>'run_id')::uuid
                   WHERE d.dataset_id=%s GROUP BY pr.document_type_id""", (release["heldout_dataset_id"],)).fetchall()}
            by_type = metrics.get("by_document_type")
            minimum = _min_stratum()
            if not strata:
                inconclusive.append("heldout_document_types_unknown")
            elif not isinstance(by_type, dict):
                inconclusive.append("stratified_metrics_missing")
            else:
                for doc_type in sorted(strata):
                    cell = by_type.get(doc_type)
                    if strata[doc_type] < minimum:
                        inconclusive.append(f"stratum_too_small:{doc_type}")
                    if not isinstance(cell, dict) or not isinstance(cell.get("critical_escape"), dict) \
                            or not isinstance(cell["critical_escape"].get("escaped"), bool) \
                            or not isinstance(cell.get("downstream_decision_correct"), bool):
                        inconclusive.append(f"stratum_metrics_missing:{doc_type}")
                        continue
                    if cell["critical_escape"]["escaped"]:
                        fail.append(f"critical_escape:{doc_type}")
                    if cell["downstream_decision_correct"] is False:
                        fail.append(f"downstream_decision_incorrect:{doc_type}")
            if release["model_backed"]:
                inconclusive.extend(self._calibration_problems(conn, tenant_id, release, calibration_digest))
            outcome = "FAIL" if fail else "INCONCLUSIVE" if inconclusive else "PASS"
            record_id = uuid4()
            conn.execute(
                """INSERT INTO release_evaluations(evaluation_record_id,release_id,tenant_id,evaluation_id,evaluation_manifest_sha256,
                       heldout_label_set_sha256,calibration_digest,outcome,reasons,recorded_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (record_id, release_id, tenant_id, evaluation_id, evaluation["manifest_sha256"],
                 heldout["label_set_sha256"], calibration_digest, outcome, Jsonb(fail + inconclusive), actor))
            to_state = "EVALUATED" if outcome == "PASS" else "INCONCLUSIVE"
            self._append(conn, release, state, to_state, actor, f"held-out evaluation {outcome}",
                         {"evaluation_id": str(evaluation_id), "reasons": fail + inconclusive})
            return {"release_id": str(release_id), "outcome": outcome, "reasons": fail + inconclusive, "state": to_state}

    @staticmethod
    def _calibration_problems(conn: Any, tenant_id: str, release: dict[str, Any], digest: str | None) -> list[str]:
        model = release["runtime_config"].get("model")
        if not isinstance(model, str) or not model:
            return ["model_reference_missing_from_runtime_config"]
        if not (isinstance(digest, str) and _HEX64.fullmatch(digest)):
            return ["valid_calibration_required_for_model_backed_release"]
        row = conn.execute("SELECT report FROM calibration_reports WHERE tenant_id=%s AND report_sha256=%s",
                           (tenant_id, digest)).fetchone()
        if row is None:
            return ["calibration_not_found"]
        problem = verify_calibration(row["report"], model_reference=model)
        return [problem] if problem else []

    def record_calibration(self, tenant_id: str, *, model_reference: str, samples: list[tuple[float, bool]],
                           actor: str) -> dict[str, Any]:
        report = build_calibration_report(samples, model_reference=model_reference)
        with self.pool.connection() as conn, conn.transaction():
            inserted = conn.execute(
                "INSERT INTO calibration_reports(report_id,tenant_id,report_sha256,model_reference,status,report,recorded_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (tenant_id,report_sha256) DO NOTHING RETURNING report_id",
                (uuid4(), tenant_id, report["report_sha256"], model_reference, report["status"], Jsonb(report), actor)).fetchone()
        return {"report_sha256": report["report_sha256"], "status": report["status"], "n": report["n"],
                "ece": report["ece"], "created": inserted is not None, "runtime_mutation": "none"}

    def approve(self, tenant_id: str, release_id: UUID, *, approver_id: str, rationale: str) -> dict[str, Any]:
        result: dict[str, Any] | None = None
        with self.pool.connection() as conn, conn.transaction():
            release = self._lock(conn, tenant_id, release_id)
            existing = conn.execute("SELECT * FROM release_approvals WHERE release_id=%s", (release_id,)).fetchone()
            if existing:
                return {"approval_id": str(existing["approval_id"]), "snapshot_sha256": existing["snapshot_sha256"], "created": False}
            state = self._state(conn, release_id)
            if state != "EVALUATED":
                raise ReleaseGateDenied(f"Only an EVALUATED release can be approved (state is {state})")
            if approver_id == release["created_by"]:
                raise ReleaseGateDenied("The approver must differ from the release creator")
            if self._frozen(conn, tenant_id):
                raise ReleaseGateDenied("Learning freeze is active")
            if release["candidate_consent_state"] not in _TRAINING_CONSENT:
                raise ReleaseGateDenied("Candidate lineage lacks training consent")
            evaluation = self._latest_evaluation(conn, release_id)
            if evaluation is None or evaluation["outcome"] != "PASS":
                raise ReleaseGateDenied("A passing sealed held-out evaluation is required")
            digest = self.snapshot_digest(conn, release, evaluation)
            approval_id = uuid4()
            conn.execute(
                "INSERT INTO release_approvals(approval_id,release_id,tenant_id,snapshot_sha256,approver_id,rationale) "
                "VALUES (%s,%s,%s,%s,%s,%s)", (approval_id, release_id, tenant_id, digest, approver_id, rationale))
            self._append(conn, release, state, "APPROVED", approver_id, rationale, {"snapshot_sha256": digest})
            result = {"approval_id": str(approval_id), "snapshot_sha256": digest, "created": True}
        if result is not None and result.get("created") and self.ledger is not None:
            self.ledger.record(
                tenant_id,
                entry_kind="RELEASE_APPROVED",
                aggregate_type="release",
                aggregate_id=release_id,
                summary={"snapshot_sha256": result["snapshot_sha256"]},
            )
        return result if result is not None else {}

    def transition(self, tenant_id: str, release_id: UUID, to_state: str, *, actor: str, reason: str,
                   detail: dict[str, Any] | None = None) -> dict[str, Any]:
        """Generic lifecycle move: serving steps and explicit rollback/demotion only."""
        if to_state not in STATES:
            raise ReleaseGateDenied("Unknown release state")
        if to_state not in _GENERIC_TARGETS:
            raise ReleaseGateDenied(f"{to_state} is reachable only through its dedicated gated operation")
        with self.pool.connection() as conn, conn.transaction():
            release = self._lock(conn, tenant_id, release_id)
            state = self._state(conn, release_id)
            if to_state not in TRANSITIONS[state]:
                raise ReleaseGateDenied(f"Transition {state} -> {to_state} is not allowed")
            if to_state in SERVING:
                if self._frozen(conn, tenant_id):
                    raise ReleaseGateDenied("Learning freeze is active")
                approval = conn.execute("SELECT snapshot_sha256 FROM release_approvals WHERE release_id=%s", (release_id,)).fetchone()
                evaluation = self._latest_evaluation(conn, release_id)
                if approval is None or evaluation is None or evaluation["outcome"] != "PASS":
                    raise ReleaseGateDenied("An approved release with a passing evaluation is required")
                if self.snapshot_digest(conn, release, evaluation) != approval["snapshot_sha256"]:
                    raise ReleaseGateDenied("Pinned snapshot no longer matches its approval")
            self._append(conn, release, state, to_state, actor, reason, detail)
            return {"release_id": str(release_id), "from_state": state, "state": to_state}

    def get(self, tenant_id: str, release_id: UUID) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            release = conn.execute("SELECT * FROM releases WHERE tenant_id=%s AND release_id=%s", (tenant_id, release_id)).fetchone()
            if release is None:
                return None
            events = conn.execute(
                "SELECT event_id,from_state,to_state,actor,reason,detail,created_at FROM release_events "
                "WHERE release_id=%s ORDER BY event_id", (release_id,)).fetchall()
            evaluations = conn.execute(
                "SELECT evaluation_record_id,evaluation_id,evaluation_manifest_sha256,heldout_label_set_sha256,"
                "calibration_digest,outcome,reasons,recorded_by,created_at FROM release_evaluations "
                "WHERE release_id=%s ORDER BY created_at", (release_id,)).fetchall()
            approval = conn.execute(
                "SELECT approval_id,snapshot_sha256,approver_id,rationale,created_at FROM release_approvals WHERE release_id=%s",
                (release_id,)).fetchone()
            return {"release": release, "state": events[-1]["to_state"], "events": events,
                    "evaluations": evaluations, "approval": approval, "learning_frozen": self._frozen(conn, tenant_id)}

    def list(self, tenant_id: str) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            return list(conn.execute(
                """SELECT r.release_id,r.candidate_kind,r.candidate_id,r.model_backed,r.created_by,r.created_at,
                          (SELECT to_state FROM release_events e WHERE e.release_id=r.release_id ORDER BY event_id DESC LIMIT 1) AS state
                   FROM releases r WHERE r.tenant_id=%s ORDER BY r.created_at,r.release_id""", (tenant_id,)).fetchall())

    def set_freeze(self, tenant_id: str, *, action: str, actor: str, reason: str) -> dict[str, Any]:
        with self.pool.connection() as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"freeze:{tenant_id}",))
            conn.execute("INSERT INTO learning_freezes(tenant_id,action,actor,reason) VALUES (%s,%s,%s,%s)",
                         (tenant_id, action, actor, reason))
            return {"learning_frozen": self._frozen(conn, tenant_id)}

    def freeze_status(self, tenant_id: str) -> dict[str, Any]:
        with self.pool.connection() as conn:
            return {"learning_frozen": self._frozen(conn, tenant_id)}

    # ----- M5.5 shadow / canary / tripwires ----------------------------
    TRIPWIRES = ("CUSTODY_FAILURE", "PROVENANCE_FAILURE", "INVALID_PIN", "CRITICAL_ESCAPE",
                 "IMMUTABLE_RULE_VIOLATION", "SAFETY_REGRESSION", "OPERATIONAL_DEGRADATION")

    def _trip(self, conn: Any, release: dict[str, Any], state: str, reason_code: str, actor: str,
              detail: dict[str, Any]) -> bool:
        demoted = state in SERVING or state == "APPROVED"
        conn.execute(
            "INSERT INTO tripwire_events(release_id,tenant_id,reason_code,actor,detail,demoted) VALUES (%s,%s,%s,%s,%s,%s)",
            (release["release_id"], release["tenant_id"], reason_code, actor, Jsonb(detail), demoted))
        if demoted:
            self._append(conn, release, state, "DEMOTED", actor, f"tripwire: {reason_code}", {"tripwire": reason_code, **detail})
        return demoted

    def trip(self, tenant_id: str, release_id: UUID, reason_code: str, *, actor: str,
             detail: dict[str, Any] | None = None) -> dict[str, Any]:
        """Record a tripwire; a live release is demoted automatically and irreversibly."""
        if reason_code not in self.TRIPWIRES:
            raise ReleaseGateDenied("Unknown tripwire reason")
        with self.pool.connection() as conn, conn.transaction():
            release = self._lock(conn, tenant_id, release_id)
            state = self._state(conn, release_id)
            demoted = self._trip(conn, release, state, reason_code, actor, detail or {})
            outcome = {"release_id": str(release_id), "reason_code": reason_code, "demoted": demoted,
                       "state": "DEMOTED" if demoted else state}
        if self.ledger is not None:
            self.ledger.record(
                tenant_id,
                entry_kind="TRIPWIRE",
                aggregate_type="release",
                aggregate_id=release_id,
                summary={"reason_code": reason_code, "demoted": outcome["demoted"]},
            )
        return outcome

    def decide(self, tenant_id: str, release_id: UUID, subject_key: str, *, actor: str) -> dict[str, Any]:
        """Deterministic, append-only routing decision. Shadow never serves; canary is bounded."""
        with self.pool.connection() as conn, conn.transaction():
            release = self._lock(conn, tenant_id, release_id)
            state = self._state(conn, release_id)
            if state not in {"SHADOW", "CANARY"}:
                raise ReleaseGateDenied(f"A release in {state} takes no routing decisions")
            approval = conn.execute("SELECT snapshot_sha256 FROM release_approvals WHERE release_id=%s", (release_id,)).fetchone()
            evaluation = self._latest_evaluation(conn, release_id)
            if (approval is None or evaluation is None
                    or self.snapshot_digest(conn, release, evaluation) != approval["snapshot_sha256"]):
                self._trip(conn, release, state, "INVALID_PIN", "tripwire", {"subject_key": subject_key})
                return {"release_id": str(release_id), "served": False, "authority": "NONE", "state": "DEMOTED",
                        "reason": "pinned snapshot invalid; release demoted"}
            existing = conn.execute(
                "SELECT * FROM routing_decisions WHERE release_id=%s AND subject_key=%s AND mode=%s",
                (release_id, subject_key, state)).fetchone()
            if existing is not None:
                return {**self._decision_view(existing), "created": False}
            percent = release["runtime_config"].get("canary_percent", 5)
            percent = percent if isinstance(percent, int) and not isinstance(percent, bool) else 5
            percent = max(0, min(25, percent))
            bucket = int(hashlib.sha256(f"{release_id}:{subject_key}".encode()).hexdigest()[:8], 16) % 100
            frozen = self._frozen(conn, tenant_id)
            if state == "SHADOW":
                served, authority, reason = False, "NONE", "shadow routes never carry authority"
            elif frozen:
                served, authority, reason = False, "NONE", "learning freeze active"
            elif bucket < percent:
                served, authority, reason = True, "BOUNDED", f"bucket {bucket} < canary {percent}%"
            else:
                served, authority, reason = False, "NONE", f"bucket {bucket} >= canary {percent}%"
            row = conn.execute(
                """INSERT INTO routing_decisions(decision_id,release_id,tenant_id,subject_key,mode,bucket,canary_percent,
                       served,authority,reason) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                (uuid4(), release_id, tenant_id, subject_key, state, bucket, percent, served, authority, reason)).fetchone()
            return {**self._decision_view(row), "created": True}

    @staticmethod
    def _decision_view(row: dict[str, Any]) -> dict[str, Any]:
        view = {key: row[key] for key in ("mode", "bucket", "canary_percent", "served", "authority", "reason")}
        view.update(decision_id=str(row["decision_id"]), release_id=str(row["release_id"]), state=row["mode"])
        return view

    def monitoring(self, tenant_id: str, release_id: UUID) -> dict[str, Any]:
        with self.pool.connection() as conn:
            if conn.execute("SELECT 1 FROM releases WHERE tenant_id=%s AND release_id=%s", (tenant_id, release_id)).fetchone() is None:
                raise PackageNotFound("Release not found")
            return {
                "decisions": list(conn.execute(
                    "SELECT mode,served,count(*) AS n FROM routing_decisions WHERE release_id=%s GROUP BY mode,served ORDER BY mode,served",
                    (release_id,)).fetchall()),
                "tripwires": list(conn.execute(
                    "SELECT tripwire_id,reason_code,actor,demoted,created_at FROM tripwire_events WHERE release_id=%s ORDER BY tripwire_id",
                    (release_id,)).fetchall()),
            }

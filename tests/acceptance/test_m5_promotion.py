from __future__ import annotations

import hashlib
import os
import unittest
from datetime import UTC, datetime
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from unittest.mock import patch

from idp_platform.api.app import app
from idp_platform.config import get_settings
from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.evaluation_repository import EvaluationRepository

from tests.acceptance import test_m5_playground as _playground


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class PromotionAcceptanceTests(_playground.PlaygroundAcceptanceTests):
    """Reuses the playground fixtures; the inherited tests are disabled below."""

    def _environment(self):
        return {**super()._environment(), "IDP_HELDOUT_MIN_PER_TYPE": "1"}

    def _evaluation(self, *, escaped=False, correct=True, suite="held-out:fixture", stratum_escaped=None, by_type=True):
        pool = create_pool(self.database_url)
        try:
            manifest = {"manifest_sha256": _sha(uuid4().hex), "suite_id": suite, "route": "fixture"}
            metrics = {"critical_escape": {"escaped": escaped}, "downstream_decision_correct": correct}
            if by_type:
                metrics["by_document_type"] = {"certificate_of_insurance": {
                    "critical_escape": {"escaped": escaped if stratum_escaped is None else stratum_escaped},
                    "downstream_decision_correct": correct}}
            return EvaluationRepository(pool).record(manifest, metrics, [])[0]
        finally:
            pool.close()

    def test_release_gates_approval_freeze_and_lifecycle(self):
        tenant, other = f"rel-a-{uuid4().hex[:8]}", f"rel-b-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    reviewer = self._headers(tenant, roles=("reviewer",))
                    consent = ("TENANT_TRAINING_ALLOWED",)
                    creator = self._headers(tenant, roles=("admin",), consent=consent,
                                            permissions=("candidate_generation",), subject="creator")
                    approver = self._headers(tenant, roles=("admin",), subject="approver")

                    def post(url, body=None, headers=creator, key=True):
                        extra = {"Idempotency-Key": uuid4().hex} if key is True else ({"Idempotency-Key": key} if key else {})
                        return client.post(url, json=body, headers={**headers, **extra})

                    runs = [self._completed_run(client, tenant) for _ in range(3)]
                    for run_id in runs:
                        client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=reviewer)
                        for occ in client.get(f"/v1/playground/runs/{run_id}", headers=reviewer).json()["field_occurrences"]:
                            r = client.post(f"/v1/playground/occurrences/{occ['occurrence_id']}/review", headers={**reviewer, "Idempotency-Key": uuid4().hex},
                                            json={"action": "CORRECT", "corrected_value": "x", "reason_code": "OCR_ERROR", "reason_confirmed": True})
                            self.assertEqual(r.status_code, 202, r.text)
                    queue = {r["run_id"]: r for r in client.get("/v1/playground/runs", headers=reviewer).json()}
                    self.assertTrue(all(sum(queue[str(run_id)]["reason_counts"].values()) >= 1 for run_id in runs))  # single aggregate query feeds queue chips
                    snaps = client.post("/v1/playground/patterns/aggregate", headers=reviewer).json()["snapshots"]
                    strong = max(snaps, key=lambda s: s["sample_count"])
                    proposal = post(f"/v1/playground/patterns/{strong['snapshot_id']}/proposals")
                    self.assertEqual(proposal.status_code, 202, proposal.text)
                    proposal_id = proposal.json()["proposal_id"]

                    # Two disjoint labelled datasets from adjudicated corrections.
                    decisions = []
                    for run_id in runs[:2]:
                        for occ in client.get(f"/v1/playground/runs/{run_id}", headers=reviewer).json()["field_occurrences"]:
                            decisions.append(next(d for d in occ["decisions"] if d["action"] == "CORRECT")["field_decision_id"])
                    label_ids = []
                    for decision_id in decisions[:2]:
                        adjudication = post(f"/v1/field-decisions/{decision_id}/adjudications", headers=approver,
                                            body={"status": "GOLD", "rationale_code": "SECOND_REVIEW", "adjudicated_at": datetime.now(UTC).isoformat()})
                        self.assertEqual(adjudication.status_code, 202, adjudication.text)
                        label = post(f"/v1/field-adjudications/{adjudication.json()['adjudication_id']}/labels", headers=approver,
                                     body={"label_schema_version": "v1"})
                        self.assertEqual(label.status_code, 202, label.text)
                        label_ids.append(label.json()["label_id"])
                    datasets = []
                    for name, ids in (("train", label_ids[:1]), ("heldout", label_ids[1:]), ("overlap", label_ids)):
                        made = post("/v1/datasets", headers=approver, body={"dataset_name": name, "label_ids": ids, "manifest": {"purpose": name}})
                        self.assertEqual(made.status_code, 202, made.text)
                        datasets.append(made.json()["dataset_id"])
                    train, heldout, overlap = datasets

                    def release_body(**kw):
                        return {"candidate_kind": "PATTERN_PROPOSAL", "candidate_id": proposal_id, "training_dataset_id": train,
                                "heldout_dataset_id": heldout, "runtime_config": {"route": "fixture", "version": 1}, **kw}

                    # Creation is admin-only, rejects unsealed (overlapping) held-out data, and is tenant-scoped.
                    self.assertEqual(post("/v1/releases", release_body(), headers=reviewer).status_code, 403)
                    self.assertEqual(post("/v1/releases", release_body(heldout_dataset_id=overlap)).status_code, 409)
                    self.assertEqual(post("/v1/releases", {**release_body(), "extra": 1}).status_code, 422)
                    no_consent = self._headers(tenant, roles=("admin",), subject="creator")
                    key = uuid4().hex
                    created = post("/v1/releases", release_body(), key=key)
                    self.assertEqual(created.status_code, 202, created.text)
                    release_id = created.json()["release_id"]
                    replay = post("/v1/releases", release_body(), key=key)
                    self.assertEqual((replay.status_code, replay.json()["created"]), (200, False))
                    self.assertEqual(post("/v1/releases", release_body(runtime_config={"route": "other"}), key=key).status_code, 409)
                    foreign = self._headers(other, roles=("admin",), subject="creator")
                    self.assertEqual(client.get(f"/v1/releases/{release_id}", headers=foreign).status_code, 404)
                    self.assertEqual(client.get("/v1/releases", headers=foreign).json(), [])
                    self.assertEqual(post(f"/v1/releases/{release_id}/approval", {"rationale": "x"}, headers=approver).status_code, 409)  # not evaluated
                    self.assertEqual(post(f"/v1/releases/{release_id}/transitions", {"to_state": "SHADOW", "reason": "x"}, headers=approver).status_code, 409)

                    # Evaluations are judged server-side: escapes fail, unsealed suites are inconclusive.
                    base = f"/v1/releases/{release_id}/evaluations"
                    bad = post(base, {"evaluation_id": str(self._evaluation(escaped=True))})
                    self.assertEqual(bad.status_code, 202, bad.text)
                    self.assertNotEqual(bad.json()["state"], "EVALUATED")
                    self.assertEqual(post(f"/v1/releases/{release_id}/approval", {"rationale": "x"}, headers=approver).status_code, 409)
                    unsealed = post(base, {"evaluation_id": str(self._evaluation(suite="dev:open"))})
                    self.assertNotEqual(unsealed.json()["state"], "EVALUATED")
                    flat = post(base, {"evaluation_id": str(self._evaluation(by_type=False))})
                    self.assertEqual((flat.json()["state"], flat.json()["reasons"]), ("INCONCLUSIVE", ["stratified_metrics_missing"]))
                    hidden = post(base, {"evaluation_id": str(self._evaluation(stratum_escaped=True))})  # aggregate hides a per-type escape
                    self.assertEqual(hidden.json()["reasons"], ["critical_escape:certificate_of_insurance"])
                    self.assertNotEqual(hidden.json()["state"], "EVALUATED")
                    good = post(base, {"evaluation_id": str(self._evaluation())})
                    self.assertEqual(good.json()["state"], "EVALUATED", good.text)

                    # Model-backed releases need a server-computed, valid, model-matched calibration report.
                    mb = post("/v1/releases", release_body(runtime_config={"route": "ollama", "model": "ollama:m"}, model_backed=True)).json()["release_id"]
                    mbase = f"/v1/releases/{mb}/evaluations"
                    ev = lambda **kw: post(mbase, {"evaluation_id": str(self._evaluation()), **kw}).json()
                    self.assertIn("valid_calibration_required_for_model_backed_release", ev()["reasons"])
                    self.assertEqual(ev(calibration_digest="a" * 64)["reasons"], ["calibration_not_found"])
                    thin = post("/v1/calibrations", {"model_reference": "ollama:m", "samples": [{"confidence": 0.9, "correct": True}] * 5}, key=False)
                    self.assertEqual((thin.status_code, thin.json()["status"]), (202, "INSUFFICIENT_SAMPLES"))
                    self.assertEqual(ev(calibration_digest=thin.json()["report_sha256"])["reasons"], ["calibration_insufficient_samples"])
                    other_model = post("/v1/calibrations", {"model_reference": "ollama:x", "samples": [{"confidence": 0.9, "correct": i % 10 != 0} for i in range(100)]}, key=False)
                    self.assertEqual(ev(calibration_digest=other_model.json()["report_sha256"])["reasons"], ["calibration_model_mismatch"])
                    valid = post("/v1/calibrations", {"model_reference": "ollama:m", "samples": [{"confidence": 0.9, "correct": i % 10 != 0} for i in range(100)]}, key=False)
                    self.assertEqual(valid.json()["status"], "VALID", valid.text)
                    self.assertEqual(post("/v1/calibrations", {"model_reference": "ollama:m", "samples": [{"confidence": 2, "correct": True}]}, key=False).status_code, 422)
                    self.assertEqual(post("/v1/calibrations", {"model_reference": "ollama:m", "samples": [{"confidence": 0.9, "correct": True}]}, headers=reviewer, key=False).status_code, 403)
                    self.assertEqual(ev(calibration_digest=valid.json()["report_sha256"])["state"], "EVALUATED")

                    # Self-approval is denied; a freeze blocks approval; then a second admin approves.
                    self.assertEqual(post(f"/v1/releases/{release_id}/approval", {"rationale": "mine"}, headers=creator).status_code, 409)
                    self.assertEqual(post("/v1/learning-freeze", {"action": "FREEZE", "reason": "incident"}, headers=approver).status_code, 202)
                    self.assertTrue(client.get("/v1/learning-freeze", headers=reviewer).json()["learning_frozen"])
                    self.assertEqual(post(f"/v1/releases/{release_id}/approval", {"rationale": "ok"}, headers=approver).status_code, 409)
                    self.assertEqual(post("/v1/learning-freeze", {"action": "UNFREEZE", "reason": "cleared"}, headers=approver).status_code, 202)
                    approved = post(f"/v1/releases/{release_id}/approval", {"rationale": "ok"}, headers=approver)
                    self.assertEqual(approved.status_code, 202, approved.text)

                    # Lifecycle graph: no skipping, freeze blocks serving, rollback is terminal.
                    go = lambda state: post(f"/v1/releases/{release_id}/transitions", {"to_state": state, "reason": "step"}, headers=approver)
                    self.assertEqual(go("ACTIVE").status_code, 409)
                    self.assertEqual(go("CANARY").status_code, 409)
                    self.assertEqual(go("SHADOW").status_code, 202)
                    post("/v1/learning-freeze", {"action": "FREEZE", "reason": "again"}, headers=approver)
                    self.assertEqual(go("CANARY").status_code, 409)
                    post("/v1/learning-freeze", {"action": "UNFREEZE", "reason": "again"}, headers=approver)
                    self.assertEqual(go("CANARY").status_code, 202)
                    self.assertEqual(go("ACTIVE").status_code, 202)
                    self.assertEqual(go("ROLLED_BACK").status_code, 202)
                    self.assertEqual(go("ACTIVE").status_code, 409)

                    detail = client.get(f"/v1/releases/{release_id}", headers=reviewer).json()
                    self.assertEqual(detail["state"], "ROLLED_BACK")
                    states = [event["to_state"] for event in detail["events"]]
                    self.assertEqual(states[0], "DRAFT")
                    self.assertIn("APPROVED", states)
                    summary = client.get("/v1/playground/promotion", headers=reviewer).json()
                    self.assertEqual(summary["releases_by_state"], {"ROLLED_BACK": 1, "EVALUATED": 1})  # EVALUATED is the model-backed calibration release

                    # M5.5: shadow has no authority, canary is bounded/deterministic, tripwires demote.
                    second = post("/v1/releases", release_body(runtime_config={"route": "fixture", "canary_percent": 25}))
                    rid = second.json()["release_id"]
                    evaluated = post(f"/v1/releases/{rid}/evaluations", {"evaluation_id": str(self._evaluation())})
                    self.assertEqual(evaluated.json()["state"], "EVALUATED")
                    self.assertEqual(post(f"/v1/releases/{rid}/approval", {"rationale": "ok"}, headers=approver).status_code, 202)
                    route = lambda key, h=reviewer: post(f"/v1/releases/{rid}/route", {"subject_key": key}, headers=h)
                    step = lambda state: post(f"/v1/releases/{rid}/transitions", {"to_state": state, "reason": "step"}, headers=approver)
                    self.assertEqual(route("doc-0").status_code, 409)  # not yet serving
                    self.assertEqual(step("SHADOW").status_code, 202)
                    shadow = route("doc-1").json()
                    self.assertEqual((shadow["served"], shadow["authority"], shadow["created"]), (False, "NONE", True))
                    self.assertEqual(route("doc-1").json()["decision_id"], shadow["decision_id"])
                    self.assertEqual(route("doc-2", self._headers(tenant, roles=("operator",))).status_code, 202)
                    self.assertEqual(route("doc-1", self._headers(other, roles=("reviewer",))).status_code, 404)
                    self.assertEqual(step("CANARY").status_code, 202)
                    decisions = [route(f"doc-{i}").json() for i in range(40)]
                    served = [d for d in decisions if d["served"]]
                    self.assertTrue(0 < len(served) < 40)
                    self.assertTrue(all(d["authority"] == "BOUNDED" and d["bucket"] < 25 for d in served))
                    self.assertTrue(all(d["authority"] == "NONE" for d in decisions if not d["served"]))
                    again = route("doc-3").json()
                    self.assertEqual((again["decision_id"], again["created"]), (decisions[3]["decision_id"], False))
                    post("/v1/learning-freeze", {"action": "FREEZE", "reason": "hold"}, headers=approver)
                    frozen = route("fresh-key").json()
                    self.assertEqual((frozen["served"], frozen["reason"]), (False, "learning freeze active"))
                    post("/v1/learning-freeze", {"action": "UNFREEZE", "reason": "done"}, headers=approver)

                    trip = f"/v1/releases/{rid}/tripwires"
                    self.assertEqual(post(trip, {"reason_code": "CRITICAL_ESCAPE"}, headers=reviewer).status_code, 403)
                    self.assertEqual(post(trip, {"reason_code": "BECAUSE"}, headers=approver).status_code, 422)
                    tripped = post(trip, {"reason_code": "CRITICAL_ESCAPE", "detail": {"field": "policy_number"}}, headers=approver)
                    self.assertEqual((tripped.status_code, tripped.json()["demoted"], tripped.json()["state"]), (202, True, "DEMOTED"))
                    self.assertEqual(route("doc-99").status_code, 409)
                    self.assertEqual(step("ACTIVE").status_code, 409)
                    monitor = client.get(f"/v1/releases/{rid}/monitoring", headers=reviewer).json()
                    self.assertEqual([t["reason_code"] for t in monitor["tripwires"]], ["CRITICAL_ESCAPE"])
                    self.assertEqual(client.get(f"/v1/releases/{rid}/monitoring", headers=foreign).status_code, 404)
                    self.assertEqual(client.get(f"/v1/releases/{rid}", headers=reviewer).json()["state"], "DEMOTED")

                with psycopg.connect(self.database_url) as connection:
                    for statement in ("UPDATE releases SET model_backed=true", "DELETE FROM release_events",
                                      "UPDATE release_events SET reason='x'", "DELETE FROM release_evaluations",
                                      "UPDATE routing_decisions SET served=true", "DELETE FROM tripwire_events"):
                        with self.assertRaisesRegex(Exception, "append-only|immutable|cannot"):
                            connection.execute(statement)
                        connection.rollback()
            finally:
                get_settings.cache_clear()


# The inherited playground tests already run in their own module.
for _name in [n for n in dir(_playground.PlaygroundAcceptanceTests) if n.startswith("test_")]:
    setattr(PromotionAcceptanceTests, _name, None)


if __name__ == "__main__":
    unittest.main()

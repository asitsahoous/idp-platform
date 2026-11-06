"""Phase D gate: the whole learning loop, end to end, on synthetic in-repo fixtures only.

reviewer correction -> pattern memory -> draft candidate -> held-out gate -> separate-admin approval
-> shadow -> canary, with the invariants asserted at every hand-off. Nothing here edits a live rule,
prompt, route, cell, skill or model, and nothing is promoted automatically.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from idp_platform.api.app import app
from idp_platform.config import get_settings

from tests.acceptance import test_m5_promotion as _promotion


class LearningLoopAcceptanceTests(_promotion.PromotionAcceptanceTests):
    def test_learning_loop_end_to_end_without_automatic_promotion(self):
        tenant = f"loop-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    reviewer = self._headers(tenant, roles=("reviewer",))
                    consent = ("TENANT_TRAINING_ALLOWED",)
                    creator = self._headers(tenant, roles=("admin",), consent=consent, permissions=("candidate_generation",), subject="creator")
                    no_consent = self._headers(tenant, roles=("admin",), subject="creator-no-consent")
                    approver = self._headers(tenant, roles=("admin",), subject="approver")

                    def post(url, body=None, headers=creator, key=True):
                        extra = {"Idempotency-Key": uuid4().hex} if key else {}
                        return client.post(url, json=body, headers={**headers, **extra})

                    # 1. Reviewer corrections on three runs (the only human input of the loop).
                    runs = [self._completed_run(client, tenant) for _ in range(3)]
                    decisions = []
                    for run_id in runs:
                        client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=reviewer)
                        for occ in client.get(f"/v1/playground/runs/{run_id}", headers=reviewer).json()["field_occurrences"]:
                            reply = client.post(f"/v1/playground/occurrences/{occ['occurrence_id']}/review",
                                                headers={**reviewer, "Idempotency-Key": uuid4().hex},
                                                json={"action": "CORRECT", "corrected_value": "x", "reason_code": "OCR_ERROR", "reason_confirmed": True})
                            self.assertEqual(reply.status_code, 202, reply.text)
                    # 2. Pattern memory aggregates them; it is evidence only.
                    snapshots = client.post("/v1/playground/patterns/aggregate", headers=reviewer).json()["snapshots"]
                    strong = max(snapshots, key=lambda s: s["sample_count"])
                    self.assertGreaterEqual(strong["sample_count"], 3)
                    # 3. A draft candidate needs training consent from the JWT, never from the body.
                    refused = post(f"/v1/playground/patterns/{strong['snapshot_id']}/proposals", headers=no_consent)
                    self.assertGreaterEqual(refused.status_code, 400)
                    proposal = post(f"/v1/playground/patterns/{strong['snapshot_id']}/proposals")
                    self.assertEqual(proposal.status_code, 202, proposal.text)
                    self.assertEqual(proposal.json().get("runtime_mutation", "none"), "none")
                    # 4. Held-out gate: disjoint, adjudicated, labelled datasets; evaluation judged server-side.
                    for run_id in runs[:2]:
                        for occ in client.get(f"/v1/playground/runs/{run_id}", headers=reviewer).json()["field_occurrences"]:
                            decisions.append(next(d for d in occ["decisions"] if d["action"] == "CORRECT")["field_decision_id"])
                    label_ids = []
                    for decision_id in decisions[:2]:
                        adjudication = post(f"/v1/field-decisions/{decision_id}/adjudications", headers=approver,
                                            body={"status": "GOLD", "rationale_code": "SECOND_REVIEW", "adjudicated_at": datetime.now(UTC).isoformat()})
                        label = post(f"/v1/field-adjudications/{adjudication.json()['adjudication_id']}/labels", headers=approver, body={"label_schema_version": "v1"})
                        self.assertEqual(label.status_code, 202, label.text)
                        label_ids.append(label.json()["label_id"])
                    train = post("/v1/datasets", headers=approver, body={"dataset_name": "loop-train", "label_ids": label_ids[:1], "manifest": {"purpose": "train"}}).json()["dataset_id"]
                    heldout = post("/v1/datasets", headers=approver, body={"dataset_name": "loop-heldout", "label_ids": label_ids[1:], "manifest": {"purpose": "heldout"}}).json()["dataset_id"]
                    release = post("/v1/releases", {"candidate_kind": "PATTERN_PROPOSAL", "candidate_id": proposal.json()["proposal_id"],
                                                    "training_dataset_id": train, "heldout_dataset_id": heldout,
                                                    "runtime_config": {"route": "fixture", "canary_percent": 25}})
                    self.assertEqual((release.status_code, release.json()["state"]), (202, "DRAFT"))
                    rid = release.json()["release_id"]
                    failed = post(f"/v1/releases/{rid}/evaluations", {"evaluation_id": str(self._evaluation(escaped=True))})
                    self.assertNotEqual(failed.json()["state"], "EVALUATED")
                    passed = post(f"/v1/releases/{rid}/evaluations", {"evaluation_id": str(self._evaluation())})
                    self.assertEqual(passed.json()["state"], "EVALUATED")
                    # No automatic promotion: a passing evaluation is not approval and not serving.
                    self.assertNotIn(client.get(f"/v1/releases/{rid}", headers=reviewer).json()["state"], {"APPROVED", "SHADOW", "CANARY", "ACTIVE"})
                    # 5. Separate-admin approval.
                    self.assertEqual(post(f"/v1/releases/{rid}/approval", {"rationale": "self"}, headers=creator).status_code, 409)
                    self.assertEqual(post(f"/v1/releases/{rid}/approval", {"rationale": "independent"}, headers=approver).status_code, 202)
                    # 6. Shadow has no authority; canary is bounded; both are explicit steps.
                    step = lambda state: post(f"/v1/releases/{rid}/transitions", {"to_state": state, "reason": "loop"}, headers=approver)
                    self.assertEqual(step("CANARY").status_code, 409)  # cannot skip shadow
                    self.assertEqual(step("SHADOW").status_code, 202)
                    shadow = post(f"/v1/releases/{rid}/route", {"subject_key": "loop-doc-1"}, headers=reviewer).json()
                    self.assertEqual((shadow["served"], shadow["authority"]), (False, "NONE"))
                    self.assertEqual(step("CANARY").status_code, 202)
                    routed = [post(f"/v1/releases/{rid}/route", {"subject_key": f"loop-doc-{i}"}, headers=reviewer).json() for i in range(40)]
                    self.assertTrue(all(d["authority"] == "BOUNDED" and d["bucket"] < 25 for d in routed if d["served"]))
                    self.assertTrue(0 < sum(1 for d in routed if d["served"]) < 40)
                    # 6b. INVALID_PIN, legitimately: a later evaluation record is appended out of band (inserts are
                    # allowed on the append-only table; no row is edited). The approved snapshot no longer matches
                    # the latest evaluation, so the next routing step must demote the release.
                    import psycopg
                    from psycopg.types.json import Jsonb
                    with psycopg.connect(self.database_url, autocommit=True) as connection:
                        extra = self._evaluation()
                        manifest_sha = connection.execute("SELECT manifest_sha256 FROM evaluation_runs WHERE evaluation_id=%s", (extra,)).fetchone()[0]
                        heldout_sha = connection.execute("SELECT heldout_label_set_sha256 FROM release_evaluations WHERE release_id=%s LIMIT 1", (rid,)).fetchone()[0]
                        connection.execute(
                            "INSERT INTO release_evaluations(evaluation_record_id,release_id,tenant_id,evaluation_id,evaluation_manifest_sha256,"
                            "heldout_label_set_sha256,calibration_digest,outcome,reasons,recorded_by) VALUES (%s,%s,%s,%s,%s,%s,NULL,'PASS',%s,%s)",
                            (uuid4(), rid, tenant, extra, manifest_sha, heldout_sha, Jsonb([]), "out-of-band-writer"))
                    demoted = post(f"/v1/releases/{rid}/route", {"subject_key": "loop-after-pin-change"}, headers=reviewer).json()
                    self.assertEqual((demoted["served"], demoted["authority"], demoted["state"]), (False, "NONE", "DEMOTED"))
                    monitor = client.get(f"/v1/releases/{rid}/monitoring", headers=reviewer).json()
                    self.assertIn("INVALID_PIN", [t["reason_code"] for t in monitor["tripwires"]])
                    self.assertEqual(client.get(f"/v1/releases/{rid}", headers=reviewer).json()["state"], "DEMOTED")
                    # 7. Invariants: tenant/consent only from JWT, and no direct mutation surfaces exist.
                    self.assertEqual(client.get(f"/v1/releases/{rid}", headers=self._headers(f"other-{uuid4().hex[:6]}", roles=("admin",))).status_code, 404)
                    for method in ("put", "patch", "delete"):
                        for surface in ("rules", "prompts", "routes", "cells", "skills", "models"):
                            reply = getattr(client, method)(f"/v1/{surface}/anything", headers=approver)
                            self.assertIn(reply.status_code, {404, 405}, (method, surface))
            finally:
                get_settings.cache_clear()


for _name in [n for n in dir(_promotion.PromotionAcceptanceTests) if n.startswith("test_") and n != "test_learning_loop_end_to_end_without_automatic_promotion"]:
    setattr(LearningLoopAcceptanceTests, _name, None)
del _name

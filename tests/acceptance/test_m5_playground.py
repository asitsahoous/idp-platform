"""M5.1 playground acceptance against a fresh PostgreSQL database."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient

from idp_platform.api.app import app
from idp_platform.auth import mint_local_test_token
from idp_platform.config import Settings, get_settings
from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding
from idp_platform.runtime.worker import LocalWorker
from idp_platform.storage.database import apply_migrations

KEY = "acceptance-test-key-which-is-at-least-32-bytes"


class PlaygroundAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ.get("IDP_ACCEPTANCE_DATABASE_URL", "")
        if not urlparse(cls.database_url).path.lstrip("/").startswith("idp_acceptance_"):
            raise RuntimeError("Playground acceptance requires an isolated idp_acceptance_ database")
        apply_migrations(cls.database_url)
        cls.artifacts = TemporaryDirectory(prefix="idp-m5-playground-")

    @classmethod
    def tearDownClass(cls):
        cls.artifacts.cleanup()

    def _environment(self):
        return {
            "IDP_DATABASE_URL": self.database_url, "IDP_ENV": "test", "IDP_OIDC_TEST_MODE": "true",
            "IDP_OIDC_HS256_TEST_KEY": KEY, "IDP_ARTIFACT_ROOT": self.artifacts.name,
        }

    def _headers(self, tenant, roles=("operator", "reviewer")):
        token = mint_local_test_token(
            key=KEY, issuer="https://local-idp.test", audience="idp-platform",
            subject=f"{tenant}-user", tenant_id=tenant, roles=roles,
        )
        return {"Authorization": f"Bearer {token}"}

    def test_shell_is_public_data_free_and_locked_down_while_data_requires_auth(self):
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    shell = client.get("/playground")
                    self.assertEqual(shell.status_code, 200)
                    self.assertIn("script-src 'self'", shell.headers["content-security-policy"])
                    self.assertEqual(shell.headers["x-content-type-options"], "nosniff")
                    self.assertEqual(client.get("/playground/assets/playground.js").status_code, 200)
                    self.assertEqual(client.get("/playground/assets/../config.py").status_code, 404)
                    self.assertEqual(client.get("/v1/playground/runs").status_code, 401)
                    forbidden = client.get("/v1/playground/runs", headers=self._headers("t", roles=("viewer",)))
                    self.assertEqual(forbidden.status_code, 403)
                    self.assertEqual(client.get("/v1/playground/evaluations", headers=self._headers("t")).status_code, 403)
                    promotion = client.get("/v1/playground/promotion", headers=self._headers("t"))
                    self.assertEqual(promotion.json()["status"], "NOT_CONFIGURED")
            finally:
                get_settings.cache_clear()

    def test_upload_status_pins_artifacts_evidence_and_tenant_isolation(self):
        binding = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        fixture = (domain_pack_path("insurance", "certificate_of_insurance", "v1") / binding.fixture_filename).read_bytes()
        tenant_a, tenant_b = f"play-a-{uuid4().hex[:8]}", f"play-b-{uuid4().hex[:8]}"
        # Earlier acceptance modules share this isolated database and leave
        # synthetic, unprocessable dispatches that would starve this worker.
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    headers = {**self._headers(tenant_a), "Idempotency-Key": uuid4().hex}
                    response = client.post(
                        "/v1/packages", headers=headers,
                        files={"file": ("parse.json", fixture, "application/vnd.idp.parse+json")},
                        data={"sector_id": "insurance", "document_type_id": "certificate_of_insurance", "type_version": "v1"},
                    )
                    self.assertEqual(response.status_code, 202, response.text)
                    run_id = response.json()["run_id"]

                    pending = client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant_a)).json()
                    self.assertEqual(pending["run"]["status"], "PENDING")
                    self.assertIsNone(pending["manifest"])
                    self.assertEqual(pending["pins"]["type_snapshot"]["document_type_id"], "certificate_of_insurance")
                    self.assertNotIn("execution_context", pending["run"])

                    settings = Settings(database_url=self.database_url, artifact_root=Path(self.artifacts.name))
                    for _ in range(10):
                        status = client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant_a)).json()["run"]["status"]
                        if status not in {"PENDING", "RUNNING"}:
                            break
                        LocalWorker(settings, owner_id="playground-worker").run_once()
                    done = client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant_a)).json()
                    self.assertEqual(done["run"]["status"], "COMPLETED")
                    self.assertEqual({a["role"] for a in done["artifacts"]}, {"source", "manifest"})
                    self.assertIn("extraction", done["manifest"])
                    self.assertTrue(any(e["event_type"] == "EXECUTION_COMPLETED" for e in done["events"]))
                    self.assertIn(run_id, [r["run_id"] for r in client.get("/v1/playground/runs", headers=self._headers(tenant_a)).json()])

                    for artifact in done["artifacts"]:
                        served = client.get(f"/v1/playground/runs/{run_id}/artifacts/{artifact['artifact_id']}", headers=self._headers(tenant_a))
                        self.assertEqual(served.status_code, 200)
                        self.assertEqual(served.headers["x-artifact-sha256"], artifact["sha256"])
                        self.assertEqual(served.headers["content-security-policy"], "sandbox")
                    self.assertEqual(
                        client.get(f"/v1/playground/runs/{run_id}/artifacts/not-part-of-run", headers=self._headers(tenant_a)).status_code, 404)

                    # Tenant B cannot see, list, or fetch anything from tenant A.
                    other = self._headers(tenant_b)
                    self.assertEqual(client.get(f"/v1/playground/runs/{run_id}", headers=other).status_code, 404)
                    self.assertNotIn(run_id, [r["run_id"] for r in client.get("/v1/playground/runs", headers=other).json()])
                    source_id = done["artifacts"][0]["artifact_id"]
                    self.assertEqual(client.get(f"/v1/playground/runs/{run_id}/artifacts/{source_id}", headers=other).status_code, 404)

                    # A tampered artifact is refused, never served.
                    manifest = next(a for a in done["artifacts"] if a["role"] == "manifest")
                    (Path(self.artifacts.name) / manifest["artifact_id"]).write_bytes(b"{}")
                    tampered = client.get(f"/v1/playground/runs/{run_id}/artifacts/{manifest['artifact_id']}", headers=self._headers(tenant_a))
                    self.assertEqual(tampered.status_code, 409)
                    self.assertIn("error", client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant_a)).json()["manifest"])
            finally:
                get_settings.cache_clear()


    def _completed_run(self, client, tenant):
        binding = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        fixture = (domain_pack_path("insurance", "certificate_of_insurance", "v1") / binding.fixture_filename).read_bytes()
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        response = client.post(
            "/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
            files={"file": ("parse.json", fixture, "application/vnd.idp.parse+json")},
            data={"sector_id": "insurance", "document_type_id": "certificate_of_insurance", "type_version": "v1"},
        )
        run_id = response.json()["run_id"]
        settings = Settings(database_url=self.database_url, artifact_root=Path(self.artifacts.name))
        for _ in range(10):
            if client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant)).json()["run"]["status"] == "COMPLETED":
                break
            LocalWorker(settings, owner_id="playground-hitl-worker").run_once()
        return run_id

    def test_hitl_review_confirms_reasons_and_appends_bounded_evidence_without_mutation(self):
        tenant, other = f"hitl-a-{uuid4().hex[:8]}", f"hitl-b-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    run_id = self._completed_run(client, tenant)
                    head = self._headers(tenant, roles=("reviewer",))
                    seeded = client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=head)
                    self.assertEqual(seeded.status_code, 202, seeded.text)
                    self.assertGreater(len(seeded.json()["occurrences"]), 0)
                    # Seeding is idempotent.
                    again = client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=head).json()
                    self.assertFalse(any(item["created"] for item in again["occurrences"]))
                    occurrences = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()["field_occurrences"]
                    occurrence = occurrences[0]
                    url = f"/v1/playground/occurrences/{occurrence['occurrence_id']}/review"

                    suggestion = client.get("/v1/playground/reason-suggestion", params={"action": "MISSING"}, headers=head).json()
                    self.assertEqual(suggestion["suggested"], "MISSING_IN_SOURCE")
                    self.assertTrue(suggestion["requires_confirmation"])

                    def post(body, key=None, headers=head):
                        return client.post(url, json=body, headers={**headers, "Idempotency-Key": key or uuid4().hex})

                    base = {"action": "CORRECT", "corrected_value": "FIXED", "reason_code": "OCR_ERROR", "reason_confirmed": True}
                    # An unconfirmed reason, a free-text taxonomy value, and a missing value are all refused.
                    self.assertEqual(post({**base, "reason_confirmed": False}).status_code, 422)
                    self.assertEqual(post({**base, "reason_code": "because I said so"}).status_code, 422)
                    self.assertEqual(post({**base, "corrected_value": None}).status_code, 422)
                    self.assertEqual(post({"action": "ACCEPT", "reason_code": "CORRECT_AS_EXTRACTED", "reason_confirmed": True,
                                           "annotation": {"page": 1, "page_width": 100, "page_height": 100, "bbox": [1, 1, 50, 50]}}).status_code, 422)
                    # UNSURE is allowed without confirmation.
                    self.assertEqual(post({"action": "ESCALATE", "reason_code": "UNSURE"}).status_code, 202)
                    # Boxes must be bounded, non-empty, finite and inside the page.
                    for bbox in ([-5, 1, 50, 50], [1, 1, 101, 50], [50, 1, 10, 50], [1, 1, 2, 50], [1, 1, 50, "x"]):
                        annotation = {"page": 1, "page_width": 100, "page_height": 100, "bbox": bbox}
                        self.assertEqual(post({**base, "annotation": annotation}).status_code, 422, bbox)
                    self.assertEqual(post({**base, "unexpected": 1}).status_code, 422)
                    # Operators cannot review; other tenants cannot see the occurrence.
                    self.assertEqual(post(base, headers=self._headers(tenant, roles=("operator",))).status_code, 403)
                    self.assertEqual(post(base, headers=self._headers(other, roles=("reviewer",))).status_code, 404)

                    annotated = {**base, "reason_suggestion": "OCR_ERROR", "note": "box redrawn", "annotation": {
                        "page": 1, "page_width": 1000, "page_height": 1200, "bbox": [10, 20, 300.5, 80]}}
                    first = post(annotated, key="hitl-key-1")
                    self.assertEqual(first.status_code, 202, first.text)
                    self.assertEqual(first.json()["runtime_mutation"], "none")
                    self.assertTrue(first.json()["annotation_recorded"])
                    replay = post(annotated, key="hitl-key-1")
                    self.assertEqual((replay.status_code, replay.json()["created"]), (200, False))
                    self.assertEqual(post({**annotated, "corrected_value": "OTHER"}, key="hitl-key-1").status_code, 409)

                    after = next(o for o in client.get(f"/v1/playground/runs/{run_id}", headers=head).json()["field_occurrences"]
                                 if o["occurrence_id"] == occurrence["occurrence_id"])
                    self.assertEqual(after["evidence_regions"], occurrence["evidence_regions"])  # original untouched
                    self.assertEqual(after["original_value"], occurrence["original_value"])
                    decision = next(d for d in after["decisions"] if d["action"] == "CORRECT")
                    self.assertEqual((decision["reason_code"], decision["reason_suggestion"], decision["reviewer_note"]),
                                     ("OCR_ERROR", "OCR_ERROR", "box redrawn"))
                    self.assertEqual(decision["reviewer_id"], f"{tenant}-user")
                    (box,) = after["annotations"]
                    run = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()
                    source = next(a for a in run["artifacts"] if a["role"] == "source")
                    self.assertEqual((box["source_sha256"], box["source_artifact_id"]), (source["sha256"], source["artifact_id"]))
                    self.assertEqual((box["page"], box["bbox"], box["field_decision_id"]), (1, [10, 20, 300.5, 80], decision["field_decision_id"]))
                    self.assertEqual(box["reviewer_id"], f"{tenant}-user")

                with psycopg.connect(self.database_url) as connection:
                    for statement in ("UPDATE field_evidence_annotations SET page=2", "DELETE FROM field_evidence_annotations"):
                        with self.assertRaisesRegex(Exception, "append-only"):
                            connection.execute(statement)
                        connection.rollback()
            finally:
                get_settings.cache_clear()


if __name__ == "__main__":
    unittest.main()

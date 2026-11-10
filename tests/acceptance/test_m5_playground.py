"""M5.1 playground acceptance against a fresh PostgreSQL database."""

from __future__ import annotations

import json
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
            "IDP_MODEL_PROVIDER": "fixture",
        }

    def _headers(self, tenant, roles=("operator", "reviewer"), consent=(), permissions=(), subject=None):
        token = mint_local_test_token(
            key=KEY, issuer="https://local-idp.test", audience="idp-platform",
            subject=subject or f"{tenant}-user", tenant_id=tenant, roles=roles, consent=consent, permissions=permissions,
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
                    self.assertEqual(promotion.json(), {"learning_frozen": False, "releases_by_state": {}})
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


    def test_playground_registry_and_quick_run_and_dev_token(self):
        tenant = f"reg-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    caps = client.get("/v1/playground/capabilities")
                    self.assertEqual(caps.status_code, 200)
                    self.assertTrue(caps.json()["dev_token_enabled"])
                    token_resp = client.post("/v1/playground/dev-token", headers={"X-Studio-Tenant": tenant})
                    self.assertEqual(token_resp.status_code, 200, token_resp.text)
                    bearer = token_resp.json()["token"]
                    headers = {**self._headers(tenant), "Authorization": f"Bearer {bearer}"}
                    registry = client.get("/v1/playground/registry", headers=headers)
                    self.assertEqual(registry.status_code, 200)
                    self.assertGreaterEqual(registry.json()["type_count"], 60)
                    detail = client.get("/v1/playground/registry/commercial_invoice", headers=headers)
                    self.assertEqual(detail.status_code, 200)
                    quick = client.post(
                        "/v1/playground/quick-run",
                        headers={**headers, "Idempotency-Key": uuid4().hex, "Content-Type": "application/json"},
                        json={"sample_id": "mixed_lc"},
                    )
                    self.assertEqual(quick.status_code, 202, quick.text)
                    self.assertIn("run_id", quick.json())
            finally:
                get_settings.cache_clear()

    def test_automatic_intake_classifies_and_queues_without_type_form(self):
        binding = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        fixture = (domain_pack_path("insurance", "certificate_of_insurance", "v1") / binding.fixture_filename).read_bytes()
        tenant = f"intake-{uuid4().hex[:8]}"
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    response = client.post(
                        "/v1/intake",
                        headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("parse.json", fixture, "application/vnd.idp.parse+json")},
                    )
                    self.assertEqual(response.status_code, 202, response.text)
                    body = response.json()
                    self.assertEqual(body["intake"]["mode"], "automatic")
                    self.assertEqual(body["intake"]["document_type_id"], "certificate_of_insurance")
                    self.assertEqual(body["type_snapshot"]["document_type_id"], "certificate_of_insurance")
            finally:
                get_settings.cache_clear()

    def test_unknown_parse_intake_queues_review_job(self):
        unknown = json.dumps({
            "artifact_id": "parse-unknown-resume",
            "source_artifact_id": "source-unknown-resume",
            "source_sha256": "c" * 64,
            "pages": [{"page_number": 1, "width": 1000, "height": 1200, "coordinate_system": "image_pixels", "rotation": 0}],
            "elements": [{"element_id": "r1", "page": 1, "bbox": [50, 50, 500, 90], "kind": "text_block",
                          "text": "Curriculum Vitae\nName: Jane Doe\nEmail: jane@example.com\nWork Experience: Engineer"}],
        }).encode()
        tenant = f"unk-{uuid4().hex[:8]}"
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    response = client.post(
                        "/v1/intake",
                        headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("resume.json", unknown, "application/vnd.idp.parse+json")},
                    )
                    self.assertEqual(response.status_code, 202, response.text)
                    body = response.json()
                    self.assertEqual(body["intake"]["execution_plan"], "review_required")
                    self.assertEqual(body["type_snapshot"]["document_type_id"], "unclassified")
                    worker = LocalWorker(get_settings(), owner_id="unk-worker")
                    self.assertEqual(worker.run_once(), 1)
                    detail = client.get(f"/v1/playground/runs/{body['run_id']}", headers=self._headers(tenant))
                    self.assertEqual(detail.status_code, 200, detail.text)
                    payload = detail.json()
                    self.assertEqual(payload["run"]["status"], "WAITING_REVIEW")
                    loop = payload["onboarding_loop"]
                    self.assertFalse(loop["auto_registered"])
                    self.assertTrue(loop["parked_for_review"])
                    self.assertEqual(loop["proposal"]["stack"], "non_identified_idp")
                    self.assertEqual(loop["proposal"]["runtime_mutation"], "none")
                    self.assertEqual(loop["proposal"]["proposed_type_id"], "curriculum_vitae")
                    self.assertEqual(loop["best_effort_extraction"]["acceptance_state"], "REVIEW_REQUIRED")
                    self.assertIn("curriculum", loop["best_effort_extraction"]["reading_order_text"])
                    self.assertGreaterEqual(len(loop["best_effort_extraction"].get("proposed_fields") or []), 1)
                    types = {event["event_type"] for event in payload["events"]}
                    self.assertIn("TYPE_ONBOARDING_PROPOSED", types)
                    self.assertIn("BEST_EFFORT_EXTRACTION_RECORDED", types)
                    proposals = client.get("/v1/playground/onboarding-proposals", headers=self._headers(tenant))
                    self.assertEqual(proposals.status_code, 200, proposals.text)
                    self.assertTrue(any(row["run_id"] == body["run_id"] for row in proposals.json()))
                    approve = client.post(
                        f"/v1/playground/runs/{body['run_id']}/onboarding/decision",
                        headers=self._headers(tenant, roles=("reviewer", "admin")),
                        json={
                            "action": "approve",
                            "type_id": "curriculum_vitae",
                            "display_name": "Resume",
                            "sector_id": "general",
                            "markers": loop["proposal"]["suggested_markers"],
                            "fields": [
                                {
                                    "field_id": item["field_id"],
                                    "label": item["label"],
                                    "definition": item.get("definition") or item["label"],
                                    "value_type": item.get("value_type") or "string",
                                    "sample_value": item.get("value") or "",
                                }
                                for item in loop["best_effort_extraction"]["proposed_fields"]
                            ],
                        },
                    )
                    self.assertEqual(approve.status_code, 200, approve.text)
                    self.assertEqual(approve.json()["type_id"], "curriculum_vitae")
                    types_list = client.get("/v1/playground/tenant-document-types", headers=self._headers(tenant))
                    self.assertTrue(any(row["type_id"] == "curriculum_vitae" for row in types_list.json()))
                    heldout = json.dumps({
                        "artifact_id": "parse-heldout-resume",
                        "source_artifact_id": "source-heldout-resume",
                        "source_sha256": "d" * 64,
                        "pages": [{"page_number": 1, "width": 1000, "height": 1200, "coordinate_system": "image_pixels", "rotation": 0}],
                        "elements": [{"element_id": "h1", "page": 1, "bbox": [50, 50, 500, 90], "kind": "text_block",
                                      "text": "Curriculum Vitae\nName: John Smith\nEmail: john@example.com\nWork Experience: Analyst"}],
                    }).encode()
                    second = client.post(
                        "/v1/intake",
                        headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("resume2.json", heldout, "application/vnd.idp.parse+json")},
                    )
                    self.assertEqual(second.status_code, 202, second.text)
                    self.assertEqual(second.json()["intake"]["document_type_id"], "curriculum_vitae")
                    self.assertEqual(second.json()["intake"]["execution_plan"], "single_extraction")
                    self.assertEqual(worker.run_once(), 1)
                    second_detail = client.get(
                        f"/v1/playground/runs/{second.json()['run_id']}", headers=self._headers(tenant)
                    )
                    self.assertEqual(second_detail.status_code, 200, second_detail.text)
                    second_body = second_detail.json()
                    extract = (second_body.get("manifest") or {}).get("extraction") or {}
                    if not extract:
                        # Graph may park at review_gate; extraction still belongs on the run events/manifest later.
                        self.assertIn(second_body["run"]["status"], {"COMPLETED", "WAITING_REVIEW", "PARKED"})
                        self.assertNotEqual(second_body["run"]["current_node"], "classify_split")
                    else:
                        self.assertTrue(any(extract[key].get("normalized_value") for key in extract))
                    docx = client.post(
                        "/v1/intake",
                        headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("cv.docx", b"PK\x03\x04not-a-pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
                    )
                    self.assertEqual(docx.status_code, 415, docx.text)
            finally:
                get_settings.cache_clear()

    def test_worker_fanout_routes_mixed_parse_segments_separately(self):
        """Mixed uploads fan out to one child run per recognized segment."""
        tenant = f"wk-intake-{uuid4().hex[:8]}"
        mixed = {
            "artifact_id": "parse-mixed-invoice-packing",
            "source_artifact_id": "source-mixed-invoice-packing",
            "source_sha256": "b" * 64,
            "pages": [
                {"page_number": 1, "width": 1000, "height": 1200, "coordinate_system": "image_pixels", "rotation": 0},
                {"page_number": 2, "width": 1000, "height": 1200, "coordinate_system": "image_pixels", "rotation": 0},
            ],
            "elements": [
                {"element_id": "m1", "page": 1, "bbox": [50, 50, 500, 90], "kind": "text_block",
                 "text": "Invoice No: 1\nInvoice Total: 5\nSeller: x"},
                {"element_id": "m2", "page": 2, "bbox": [50, 50, 500, 90], "kind": "text_block",
                 "text": "Packing List No: 1\nBeneficiary: y"},
            ],
        }
        payload = json.dumps(mixed).encode("utf-8")
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    response = client.post(
                        "/v1/packages",
                        headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("mixed.json", payload, "application/vnd.idp.parse+json")},
                        data={
                            "sector_id": "trade_finance",
                            "document_type_id": "commercial_invoice",
                            "type_version": "v1",
                        },
                    )
                    self.assertEqual(response.status_code, 202, response.text)
                    run_id = response.json()["run_id"]
                    settings = Settings(database_url=self.database_url, artifact_root=Path(self.artifacts.name))
                    worker = LocalWorker(settings, owner_id="worker-intake-test")
                    self.assertTrue(worker.run_once())
                    parent = client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant)).json()
                    self.assertEqual(parent["run"]["status"], "COMPLETED")
                    self.assertEqual(parent["manifest"]["acceptance_state"], "SEGMENT_FAN_OUT")
                    child_ids = parent["manifest"]["child_run_ids"]
                    packet_id = parent["manifest"]["packet_id"]
                    self.assertIsNotNone(packet_id)
                    self.assertEqual(len(child_ids), 2)
                    stages = {row["stage"]: row for row in parent["stages"]}
                    self.assertEqual(stages["split"]["state"], "UNKNOWN")
                    self.assertEqual(stages["extract"]["state"], "not executed")
                    for _ in range(16):
                        worker.run_once()
                    child_details = [
                        client.get(f"/v1/playground/runs/{child}", headers=self._headers(tenant)).json()
                        for child in child_ids
                    ]
                    statuses = {detail["run"]["status"] for detail in child_details}
                    self.assertNotIn("PENDING", statuses)
                    self.assertNotIn("FAILED", statuses)
                    routed_types = {detail["run"]["document_type_id"] for detail in child_details}
                    self.assertEqual(routed_types, {"commercial_invoice", "packing_list"})
                    packet_ids = {detail["packets"][0]["packet_id"] for detail in child_details if detail["packets"]}
                    self.assertEqual(packet_ids, {packet_id})
            finally:
                get_settings.cache_clear()

    def test_automatic_intake_mixed_parse_declares_segment_fanout(self):
        """POST /v1/intake surfaces segment fan-out before the worker runs."""
        tenant = f"wk-intake-auto-{uuid4().hex[:8]}"
        mixed_path = Path(__file__).resolve().parents[2] / "samples" / "trade_finance" / "tf_mixed_invoice_packing.json"
        payload = mixed_path.read_bytes()
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    response = client.post(
                        "/v1/intake",
                        headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("mixed.json", payload, "application/vnd.idp.parse+json")},
                    )
                    self.assertEqual(response.status_code, 202, response.text)
                    body = response.json()
                    self.assertEqual(body["intake"]["execution_plan"], "segment_fanout")
                    self.assertEqual(body["intake"]["anticipated_acceptance_state"], "SEGMENT_FAN_OUT")
                    self.assertEqual(len(body["intake"]["proposed_segments"]), 2)
                    run_id = body["run_id"]
                    settings = Settings(database_url=self.database_url, artifact_root=Path(self.artifacts.name))
                    worker = LocalWorker(settings, owner_id="worker-intake-auto")
                    self.assertTrue(worker.run_once())
                    parent = client.get(f"/v1/playground/runs/{run_id}", headers=self._headers(tenant)).json()
                    self.assertEqual(parent["manifest"]["acceptance_state"], "SEGMENT_FAN_OUT")
                    self.assertEqual(len(parent["manifest"]["child_run_ids"]), 2)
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

    def test_pattern_memory_is_tenant_scoped_append_only_and_only_proposes_inert_drafts(self):
        tenant, other = f"mem-a-{uuid4().hex[:8]}", f"mem-b-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    head = self._headers(tenant, roles=("reviewer",))
                    runs = [self._completed_run(client, tenant) for _ in range(3)]
                    for run_id in runs:
                        client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=head)

                    def review_all(run_id, action="CORRECT"):
                        for occ in client.get(f"/v1/playground/runs/{run_id}", headers=head).json()["field_occurrences"]:
                            body = {"action": action, "reason_code": "OCR_ERROR", "reason_confirmed": True}
                            if action == "CORRECT":
                                body["corrected_value"] = "x"
                            r = client.post(f"/v1/playground/occurrences/{occ['occurrence_id']}/review", json=body,
                                            headers={**head, "Idempotency-Key": uuid4().hex})
                            self.assertEqual(r.status_code, 202, r.text)

                    # Short-term context is per run and influences nothing else.
                    fresh = client.get(f"/v1/playground/runs/{runs[0]}/review-context", headers=head).json()
                    self.assertEqual((fresh["scope"], fresh["influences_future_runs"]), ("this_run_only", False))
                    self.assertEqual(len(fresh["fields_unreviewed"]), fresh["fields_total"])
                    review_all(runs[0])
                    reviewed = client.get(f"/v1/playground/runs/{runs[0]}/review-context", headers=head).json()
                    self.assertEqual(reviewed["fields_unreviewed"], [])
                    untouched = client.get(f"/v1/playground/runs/{runs[1]}/review-context", headers=head).json()
                    self.assertEqual(len(untouched["fields_unreviewed"]), untouched["fields_total"])

                    # One run alone is below the proposal threshold.
                    first = client.post("/v1/playground/patterns/aggregate", headers=head).json()["snapshots"]
                    self.assertTrue(first and all(s["created"] for s in first))
                    again = client.post("/v1/playground/patterns/aggregate", headers=head).json()["snapshots"]
                    self.assertFalse(any(s["created"] for s in again))
                    admin = self._headers(tenant, roles=("admin",), consent=("TENANT_TRAINING_ALLOWED",), permissions=("candidate_generation",))
                    weak = min(first, key=lambda s: s["sample_count"])
                    self.assertLess(weak["sample_count"], 5)
                    self.assertEqual(client.post(f"/v1/playground/patterns/{weak['snapshot_id']}/proposals",
                                                 headers={**admin, "Idempotency-Key": uuid4().hex}).status_code, 422)

                    review_all(runs[1]); review_all(runs[2])
                    second = client.post("/v1/playground/patterns/aggregate", headers=head).json()["snapshots"]
                    self.assertTrue(any(s["created"] for s in second))
                    stored = client.get("/v1/playground/patterns", headers=head).json()
                    self.assertGreater(len(stored), len(first))  # history is appended, never rewritten
                    for old in first:  # earlier snapshots are intact
                        kept = next(s for s in stored if s["snapshot_id"] == old["snapshot_id"])
                        self.assertEqual(kept["sample_count"], old["sample_count"])
                    strong = max(second, key=lambda s: s["sample_count"])
                    self.assertGreaterEqual(strong["sample_count"], 5)
                    self.assertEqual(strong["action_counts"], {"CORRECT": strong["sample_count"]})

                    url = f"/v1/playground/patterns/{strong['snapshot_id']}/proposals"
                    key = uuid4().hex
                    self.assertEqual(client.post(url, headers={**head, "Idempotency-Key": key}).status_code, 403)
                    no_consent = self._headers(tenant, roles=("admin",), permissions=("candidate_generation",))
                    self.assertEqual(client.post(url, headers={**no_consent, "Idempotency-Key": key}).status_code, 403)
                    made = client.post(url, headers={**admin, "Idempotency-Key": key})
                    self.assertEqual(made.status_code, 202, made.text)
                    self.assertEqual((made.json()["status"], made.json()["runtime_mutation"]), ("DRAFT", "none"))
                    replay = client.post(url, headers={**admin, "Idempotency-Key": key})
                    self.assertEqual((replay.status_code, replay.json()["created"]), (200, False))
                    self.assertEqual(client.post(url, headers={**admin, "Idempotency-Key": uuid4().hex}).status_code, 409)
                    proposals = client.get("/v1/playground/pattern-proposals", headers=head).json()
                    self.assertEqual(len(proposals), 1)
                    self.assertEqual(proposals[0]["proposal"]["runtime_targets"], [])
                    self.assertEqual(proposals[0]["proposal"]["kind"], "REVIEW_RECOMMENDATION")

                    # Another tenant sees none of it and cannot propose from it.
                    foreign = self._headers(other, roles=("admin",), consent=("TENANT_TRAINING_ALLOWED",), permissions=("candidate_generation",))
                    self.assertEqual(client.get("/v1/playground/patterns", headers=foreign).json(), [])
                    self.assertEqual(client.get("/v1/playground/pattern-proposals", headers=foreign).json(), [])
                    self.assertEqual(client.post(url, headers={**foreign, "Idempotency-Key": uuid4().hex}).status_code, 404)

                with psycopg.connect(self.database_url) as connection:
                    for table in ("pattern_memory_snapshots", "pattern_proposals"):
                        with self.assertRaisesRegex(Exception, "append-only"):
                            connection.execute(f"DELETE FROM {table}")
                        connection.rollback()
            finally:
                get_settings.cache_clear()


if __name__ == "__main__":
    unittest.main()

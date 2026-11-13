from __future__ import annotations

import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from fastapi.testclient import TestClient

from idp_platform.api.app import app
from idp_platform.config import Settings, get_settings
from idp_platform.contracts.packet import PacketSubmission
from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding, resolve_packet_manifest
from idp_platform.runtime.worker import LocalWorker
from idp_platform.storage.database import create_pool
from idp_platform.storage.packet_repository import PacketRepository

from tests.acceptance import test_m5_playground as _playground

STATIC = Path(__file__).resolve().parents[2] / "src" / "idp_platform" / "api" / "playground_static"


class PlaygroundUiAcceptanceTests(_playground.PlaygroundAcceptanceTests):
    def test_static_ui_keeps_the_safety_invariants_and_palette(self):
        script = (STATIC / "playground.js").read_text(encoding="utf-8")
        css = (STATIC / "playground.css").read_text(encoding="utf-8")
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "localStorage",
                          "setAttribute(\"style\"", "auto-accepted", "X-Tenant-ID", "tenant_id", "reviewer_id:"):
            self.assertNotIn(forbidden, script, forbidden)
        self.assertIn("sessionStorage", script)
        self.assertIn("idp-session-lens", script)
        self.assertIn("sourceDocumentPane", script)
        self.assertIn("Run intake", script)
        self.assertIn("Run sample", script)
        self.assertIn("sample-run", script)
        self.assertIn("mintDevTokenIfEnabled", script)
        self.assertIn("setNotice", script)
        self.assertIn("Playground", script)
        self.assertIn("Types", script)
        self.assertIn("Integrate", script)
        self.assertIn("parse", script)
        self.assertIn("classify", script)
        self.assertIn("split", script)
        self.assertIn("extract", script)
        self.assertIn("machine-proposed", script)
        self.assertNotRegex(script, r"\bstyle\s*[:=]\s*[\"']")
        for colour in ("#0F2440", "#174A7E", "#0E9B8B"):
            self.assertIn(colour, css)
        self.assertNotIn("@import", css)
        self.assertNotIn("url(http", css)
        # No one-click promote/rollback controls or credential surfaces in the UI.
        for banned in ("/transitions", "/approval", "/tripwires", "api key", "credits"):
            self.assertNotIn(banned, script.lower(), banned)

    def test_contract_and_run_stage_bar_come_from_the_server(self):
        tenant = f"ui-a-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    self.assertEqual(client.get("/v1/playground/contract").status_code, 401)
                    contract = client.get("/v1/playground/contract", headers=self._headers(tenant, roles=("operator",))).json()
                    sectors = {s["sector_id"]: {t["document_type_id"]: t["versions"] for t in s["document_types"]} for s in contract["sectors"]}
                    self.assertIn("v1", sectors["insurance"]["certificate_of_insurance"])
                    self.assertIn("bill_of_lading", sectors["trade_finance"])
                    self.assertIn("application/pdf", contract["accepted_media_types"])
                    self.assertGreater(contract["max_upload_bytes"], 0)
                    self.assertNotIn("credit", contract["tier"].lower().replace("no credits", ""))

                    run_id = self._completed_run(client, tenant)
                    head = self._headers(tenant, roles=("reviewer",))
                    detail = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()
                    stages = {s["stage"]: s["state"] for s in detail["stages"]}
                    self.assertEqual(
                        list(stages),
                        ["intake", "classify", "split", "parse", "extract", "review", "manifest"],
                    )
                    self.assertEqual((stages["classify"], stages["review"]), ("not executed", "not executed"))
                    self.assertEqual((stages["extract"], stages["manifest"]), ("recorded", "recorded"))
                    self.assertIsInstance(detail["missing_evidence"], list)
                    client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=head)
                    mid = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()
                    self.assertEqual({s["stage"]: s["state"] for s in mid["stages"]}["review"], "in progress")
                    for occ in mid["field_occurrences"]:
                        client.post(f"/v1/playground/occurrences/{occ['occurrence_id']}/review", headers={**head, "Idempotency-Key": uuid4().hex},
                                    json={"action": "ACCEPT", "reason_code": "CORRECT_AS_EXTRACTED", "reason_confirmed": True})
                    done = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()
                    self.assertEqual({s["stage"]: s["state"] for s in done["stages"]}["review"], "complete")
            finally:
                get_settings.cache_clear()

    def test_governed_stage_execution_is_authenticated_tenant_scoped_idempotent_and_advisory(self):
        tenant, other = f"ui-b-{uuid4().hex[:8]}", f"ui-c-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
                    fixture = (domain_pack_path("trade_finance", "commercial_invoice", "v1") / binding.fixture_filename).read_bytes()
                    with psycopg.connect(self.database_url, autocommit=True) as connection:
                        connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
                    response = client.post(
                        "/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("parse.json", fixture, "application/vnd.idp.parse+json")},
                        data={"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"})
                    run_id = UUID(response.json()["run_id"])
                    manifest, digest = resolve_packet_manifest("trade_finance", "letter_of_credit", "v1")
                    pool = create_pool(self.database_url)
                    try:
                        packets = PacketRepository(pool)
                        packet_id = packets.submit_packet(PacketSubmission(tenant, uuid4().hex, uuid4().hex, "trade_finance", "letter_of_credit", "v1", digest)).packet_id
                        self.assertTrue(packets.attach_document(tenant, packet_id, run_id, provenance={"origin": "ui-test"}, original_pages=(1,)))
                    finally:
                        pool.close()
                    head = self._headers(tenant, roles=("reviewer",))
                    link = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()["packets"][0]
                    url = f"/v1/playground/packets/{packet_id}/documents/{link['packet_document_id']}/stage-execution"

                    self.assertEqual(client.post(url).status_code, 401)
                    self.assertEqual(client.post(url, headers=self._headers(tenant, roles=("operator",))).status_code, 403)
                    self.assertEqual(client.post(url, headers=self._headers(other, roles=("reviewer",))).status_code, 404)
                    self.assertEqual(client.post(url, json={"candidate_document_types": ["bill_of_lading", "made_up"]}, headers=head).status_code, 422)
                    self.assertEqual(client.post(url, json={"unexpected": 1}, headers=head).status_code, 422)

                    first = client.post(url, headers=head)
                    self.assertEqual(first.status_code, 202, first.text)
                    body = first.json()
                    self.assertEqual((body["classification"]["disposition"], body["classification"]["document_type_id"]), ("KNOWN", "commercial_invoice"))
                    self.assertTrue(body["segmentation_confirmed"])
                    self.assertEqual((body["acceptance_effect"], body["runtime_mutation"]), ("none", "none"))
                    again = client.post(url, headers=head).json()
                    self.assertEqual(again["stage_record_ids"], body["stage_record_ids"])  # deterministic replay, no duplicates

                    with psycopg.connect(self.database_url) as connection:
                        count = connection.execute(
                            "SELECT count(*) FROM document_stage_records WHERE packet_document_id=%s", (link["packet_document_id"],)).fetchone()[0]
                    self.assertEqual(count, 2)
                    stages = {s["stage"]: s["state"] for s in client.get(f"/v1/playground/runs/{run_id}", headers=head).json()["stages"]}
                    self.assertEqual(stages["classify"], "KNOWN")
                    # A KNOWN classification still never makes the run or packet accepted.
                    packet = client.get(f"/v1/packets/{packet_id}", headers=self._headers(tenant, roles=("reviewer",))).json()
                    self.assertNotEqual(packet["status"], "COMPLETE")
            finally:
                get_settings.cache_clear()


    def test_pdf_pages_render_out_of_process_and_queue_rows_carry_reason_counts(self):
        import io

        import pypdfium2 as pdfium

        document = pdfium.PdfDocument.new()
        document.new_page(200, 100)
        buffer = io.BytesIO()
        document.save(buffer)
        pdf = buffer.getvalue()
        tenant, other = f"ui-e-{uuid4().hex[:8]}", f"ui-f-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    head = self._headers(tenant, roles=("reviewer",))
                    submitted = client.post(
                        "/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("doc.pdf", pdf, "application/pdf")},
                        data={"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"})
                    self.assertEqual(submitted.status_code, 202, submitted.text)
                    run_id = submitted.json()["run_id"]
                    url = f"/v1/playground/runs/{run_id}/pages/1/image"
                    self.assertEqual(client.get(url).status_code, 401)
                    self.assertEqual(client.get(url, headers=self._headers(other, roles=("reviewer",))).status_code, 404)
                    page = client.get(url, headers=head)
                    self.assertEqual(page.status_code, 200, page.text)
                    self.assertTrue(page.content.startswith(b"\x89PNG\r\n\x1a\n"))
                    self.assertEqual((page.headers["X-Page-Width"], page.headers["X-Page-Count"]), ("200.0", "1"))
                    self.assertEqual(client.get(f"/v1/playground/runs/{run_id}/pages/2/image", headers=head).status_code, 422)
                    self.assertEqual(client.get(f"/v1/playground/runs/{run_id}/pages/0/image", headers=head).status_code, 422)
                    rows = client.get("/v1/playground/runs", headers=head).json()
                    self.assertEqual(rows[0]["reason_counts"], {})
                    # Image sources have no render endpoint; the UI shows them directly.
                    image = client.post(
                        "/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("scan.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")},
                        data={"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"})
                    if image.status_code == 202:
                        self.assertEqual(client.get(f"/v1/playground/runs/{image.json()['run_id']}/pages/1/image", headers=head).status_code, 409)
            finally:
                get_settings.cache_clear()

    def test_intake_refuses_unsupported_or_mislabelled_sources_before_queueing(self):
        tenant = f"ui-g-{uuid4().hex[:8]}"
        data = {"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"}
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    def post(name, content, media):
                        return client.post("/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                                           files={"file": (name, content, media)}, data=data)
                    self.assertEqual(post("a.docx", b"PK\x03\x04junk", "application/octet-stream").status_code, 415)
                    self.assertEqual(post("a.csv", b"a,b\n1,2\n", "text/csv").status_code, 415)
                    self.assertEqual(post("a.pdf", b"not a pdf", "application/pdf").status_code, 415)
                    self.assertEqual(post("a.png", b"%PDF-1.7 body", "image/png").status_code, 415)  # mislabelled
                    self.assertEqual(post("p.json", b"not json", "application/vnd.idp.parse+json").status_code, 415)
                    self.assertEqual(post("p.json", b"[1,2]", "application/vnd.idp.parse+json").status_code, 415)
                    # Modeled documentary_credit accepts fixture intake.
                    credit = client.post("/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                                         files={"file": ("c.json", b"{}", "application/vnd.idp.parse+json")},
                                         data={**data, "document_type_id": "documentary_credit"})
                    self.assertEqual(credit.status_code, 202)
                    # Recognised-only types still cannot be submitted for extraction.
                    unmodeled = client.post("/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                                            files={"file": ("g.json", b"{}", "application/vnd.idp.parse+json")},
                                            data={**data, "document_type_id": "advance_payment_guarantee"})
                    self.assertEqual(unmodeled.status_code, 404)
            finally:
                get_settings.cache_clear()

    def test_sandbox_parse_output_is_persisted_as_canonical_artifact_and_drives_stage_execution(self):
        import struct
        import zlib

        def png() -> bytes:
            raw = b"\x00\xff\xff\xff"
            chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
            return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

        class StubParser:
            def parse(self, source, content):
                return {"artifact_id": f"parse-{source.sha256[:8]}", "source_artifact_id": source.artifact_id,
                        "source_sha256": source.sha256, "parser": {"name": "stub", "version": "1"}, "schema_version": "1.0",
                        "pages": [{"page_number": 1, "width": 100, "height": 100, "rotation": 0, "coordinate_system": "image_pixels"}],
                        "elements": [{"element_id": "e1", "page": 1, "bbox": [1, 1, 50, 20], "kind": "text_block",
                                      "text": "Invoice No: 77\nInvoice Total: 5\nSeller: ACME"}]}

        tenant = f"ui-d-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    with psycopg.connect(self.database_url, autocommit=True) as connection:
                        connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
                    response = client.post(
                        "/v1/packages", headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
                        files={"file": ("scan.png", png(), "image/png")},
                        data={"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"})
                    self.assertEqual(response.status_code, 202, response.text)
                    run_id = UUID(response.json()["run_id"])
                    manifest, digest = resolve_packet_manifest("trade_finance", "letter_of_credit", "v1")
                    pool = create_pool(self.database_url)
                    try:
                        packets = PacketRepository(pool)
                        packet_id = packets.submit_packet(PacketSubmission(tenant, uuid4().hex, uuid4().hex, "trade_finance", "letter_of_credit", "v1", digest)).packet_id
                        packets.attach_document(tenant, packet_id, run_id, provenance={"origin": "ui-test"}, original_pages=(1,))
                    finally:
                        pool.close()
                    head = self._headers(tenant, roles=("reviewer",))
                    link = client.get(f"/v1/playground/runs/{run_id}", headers=head).json()["packets"][0]
                    url = f"/v1/playground/packets/{packet_id}/documents/{link['packet_document_id']}/stage-execution"
                    # Nothing recorded yet: fail closed.
                    self.assertEqual(client.post(url, headers=head).status_code, 409)
                    settings = Settings(database_url=self.database_url, artifact_root=Path(self.artifacts.name))
                    with patch("idp_platform.runtime.worker.DoclingSandboxParser", StubParser):
                        for _ in range(3):
                            LocalWorker(settings, owner_id="parse-persist-worker").run_once()
                    with psycopg.connect(self.database_url) as connection:
                        recorded = [{"payload": r[0]} for r in connection.execute(
                            "SELECT payload FROM execution_events WHERE run_id=%s AND event_type='PARSE_ARTIFACT_RECORDED'",
                            (run_id,)).fetchall()]
                    self.assertEqual(len(recorded), 1)
                    result = client.post(url, headers=head)
                    self.assertEqual(result.status_code, 202, result.text)
                    self.assertEqual(result.json()["classification"]["document_type_id"], "commercial_invoice")
                    # A tampered parse artifact is refused, not trusted.
                    stored = Path(self.artifacts.name) / recorded[0]["payload"]["parse_artifact_id"]
                    original = stored.read_bytes()
                    stored.write_bytes(original + b" ")
                    try:
                        self.assertEqual(client.post(url, headers=head).status_code, 409)
                    finally:
                        stored.write_bytes(original)
            finally:
                get_settings.cache_clear()


for _name in [n for n in dir(_playground.PlaygroundAcceptanceTests) if n.startswith("test_")]:
    setattr(PlaygroundUiAcceptanceTests, _name, None)


if __name__ == "__main__":
    unittest.main()

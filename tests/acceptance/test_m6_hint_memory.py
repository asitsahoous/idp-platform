"""L1 hint memory: GOLD corrections freeze a catalog that only escalates later runs."""

from __future__ import annotations

import os
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient

from idp_platform.api.app import app
from idp_platform.auth import mint_local_test_token
from idp_platform.config import Settings, get_settings
from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding
from idp_platform.runtime.worker import LocalWorker
from idp_platform.storage.database import apply_migrations
from idp_platform.storage.hint_repository import EMPTY_HINT_CATALOG_SHA256
from urllib.parse import urlparse

KEY = "acceptance-test-key-which-is-at-least-32-bytes"


class HintMemoryAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ.get("IDP_ACCEPTANCE_DATABASE_URL", "")
        if not urlparse(cls.database_url).path.lstrip("/").startswith("idp_acceptance_"):
            raise unittest.SkipTest("Playground acceptance requires an isolated idp_acceptance_ database")
        apply_migrations(cls.database_url)
        from tempfile import TemporaryDirectory

        cls.artifacts = TemporaryDirectory(prefix="idp-m6-hints-")

    @classmethod
    def tearDownClass(cls):
        cls.artifacts.cleanup()

    def _environment(self):
        return {
            "IDP_DATABASE_URL": self.database_url, "IDP_ENV": "test", "IDP_OIDC_TEST_MODE": "true",
            "IDP_OIDC_HS256_TEST_KEY": KEY, "IDP_ARTIFACT_ROOT": self.artifacts.name,
        }

    def _headers(self, tenant, roles=("operator", "reviewer"), consent=(), permissions=(), subject=None):
        token = mint_local_test_token(
            key=KEY, issuer="https://local-idp.test", audience="idp-platform",
            subject=subject or f"{tenant}-user", tenant_id=tenant, roles=roles, consent=consent, permissions=permissions,
        )
        return {"Authorization": f"Bearer {token}"}

    def _submit(self, client, tenant):
        binding = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        fixture = (domain_pack_path("insurance", "certificate_of_insurance", "v1") / binding.fixture_filename).read_bytes()
        with psycopg.connect(self.database_url, autocommit=True) as connection:
            connection.execute("UPDATE outbox_events SET published_at=now() WHERE published_at IS NULL")
        response = client.post(
            "/v1/packages",
            headers={**self._headers(tenant), "Idempotency-Key": uuid4().hex},
            files={"file": ("parse.json", fixture, "application/vnd.idp.parse+json")},
            data={"sector_id": "insurance", "document_type_id": "certificate_of_insurance", "type_version": "v1"},
        )
        self.assertEqual(response.status_code, 202, response.text)
        return response.json()["run_id"]

    def _drain(self, client, tenant, run_id):
        settings = Settings(database_url=self.database_url, artifact_root=Path(self.artifacts.name))
        headers = self._headers(tenant)
        for _ in range(12):
            status = client.get(f"/v1/playground/runs/{run_id}", headers=headers).json()["run"]["status"]
            if status not in {"PENDING", "RUNNING"}:
                return status
            LocalWorker(settings, owner_id="hint-worker").run_once()
        return client.get(f"/v1/playground/runs/{run_id}", headers=headers).json()["run"]["status"]

    def test_gold_corrections_escalate_the_next_run_without_changing_values(self):
        tenant, other = f"hint-a-{uuid4().hex[:8]}", f"hint-b-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    reviewer = self._headers(tenant, roles=("reviewer",))
                    admin = self._headers(tenant, roles=("admin",), subject="adjudicator")

                    def complete():
                        run_id = self._submit(client, tenant)
                        self.assertEqual(self._drain(client, tenant, run_id), "COMPLETED", run_id)
                        return run_id

                    def correct_and_gold(run_id, field_id=None):
                        client.post(f"/v1/playground/runs/{run_id}/occurrences", headers=reviewer)
                        occurrences = client.get(f"/v1/playground/runs/{run_id}", headers=reviewer).json()["field_occurrences"]
                        self.assertTrue(occurrences, run_id)
                        target = next(o for o in occurrences if field_id is None or o["field_id"] == field_id)
                        reply = client.post(
                            f"/v1/playground/occurrences/{target['occurrence_id']}/review",
                            headers={**reviewer, "Idempotency-Key": uuid4().hex},
                            json={"action": "CORRECT", "corrected_value": "x", "reason_code": "OCR_ERROR", "reason_confirmed": True},
                        )
                        self.assertEqual(reply.status_code, 202, reply.text)
                        gold = client.post(
                            f"/v1/field-decisions/{reply.json()['field_decision_id']}/adjudications",
                            headers={**admin, "Idempotency-Key": uuid4().hex},
                            json={"status": "GOLD", "rationale_code": "SECOND_REVIEW", "adjudicated_at": datetime.now(UTC).isoformat()},
                        )
                        self.assertEqual(gold.status_code, 202, gold.text)
                        return target["field_id"]

                    first, second = complete(), complete()
                    field_id = correct_and_gold(first)
                    self.assertEqual(correct_and_gold(second, field_id), field_id)

                    hinted_id = self._submit(client, tenant)
                    status = self._drain(client, tenant, hinted_id)
                    self.assertEqual(status, "WAITING_REVIEW")
                    detail = client.get(f"/v1/playground/runs/{hinted_id}", headers=reviewer).json()
                    self.assertEqual(len(detail["pins"]["hint_set_sha256"]), 64)
                    self.assertNotEqual(detail["pins"]["hint_set_sha256"], EMPTY_HINT_CATALOG_SHA256)
                    self.assertEqual(len(detail["pins"]["prompt_set_sha256"]), 64)
                    self.assertIn(field_id, detail["hinted_fields"])
                    self.assertEqual(detail["hint_set_sha256"], detail["pins"]["hint_set_sha256"])
                    self.assertEqual(len(detail["layout_signature"]), 64)
                    prepared = next(
                        event for event in detail["events"] if event["event_type"] == "REVIEW_CASE_PREPARED"
                    )
                    self.assertIn(field_id, prepared["payload"]["hinted_fields"])
                    self.assertEqual(prepared["payload"]["hint_set_sha256"], detail["pins"]["hint_set_sha256"])

                    foreign = self._submit(client, other)
                    self.assertEqual(self._drain(client, other, foreign), "COMPLETED")
                    foreign_pins = client.get(f"/v1/playground/runs/{foreign}", headers=self._headers(other)).json()["pins"]
                    self.assertEqual(foreign_pins["hint_set_sha256"], EMPTY_HINT_CATALOG_SHA256)

                    snapshots = client.post("/v1/playground/patterns/aggregate", headers=reviewer).json()["snapshots"]
                    self.assertTrue(snapshots)

                with psycopg.connect(self.database_url, row_factory=psycopg.rows.dict_row) as connection:
                    counts = {
                        table: connection.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]
                        for table in ("hint_sets", "hint_set_bindings")
                    }
                    self.assertGreater(counts["hint_sets"], 0)
                    self.assertGreater(counts["hint_set_bindings"], 0)
                    for table in ("hint_sets", "hint_set_bindings"):
                        with self.assertRaisesRegex(Exception, "append-only"):
                            connection.execute(f"UPDATE {table} SET tenant_id=tenant_id")
                        connection.rollback()
            finally:
                get_settings.cache_clear()


if __name__ == "__main__":
    unittest.main()

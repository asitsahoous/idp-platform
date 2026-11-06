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


if __name__ == "__main__":
    unittest.main()

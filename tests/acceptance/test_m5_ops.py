from __future__ import annotations

import json
import logging
import os
import unittest
from uuid import uuid4
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

from idp_platform.api.app import app
from idp_platform.config import get_settings
from idp_platform.observability import JsonFormatter
from idp_platform.storage.ops_repository import verify_audit_chain

from tests.acceptance import test_m5_playground as _playground


class OpsAcceptanceTests(_playground.PlaygroundAcceptanceTests):
    def test_logs_metrics_retention_audit_export_and_recovery_report(self):
        tenant, other = f"ops-a-{uuid4().hex[:8]}", f"ops-b-{uuid4().hex[:8]}"
        with patch.dict(os.environ, self._environment()):
            get_settings.cache_clear()
            try:
                with TestClient(app) as client:
                    admin = self._headers(tenant, roles=("admin",), subject="ops-admin")
                    reviewer = self._headers(tenant, roles=("reviewer",))
                    foreign = self._headers(other, roles=("admin",))

                    # Structured request logs carry correlation IDs and never the clear tenant ID or token.
                    run_id = str(uuid4())
                    with self.assertLogs("idp_platform.request", level="INFO") as captured:
                        client.get(f"/v1/playground/runs/{run_id}", headers={**reviewer, "X-Request-ID": "req-123"})
                    record = captured.records[-1]
                    rendered = json.loads(JsonFormatter().format(record))
                    self.assertEqual((rendered["request_id"], rendered["run_id"], rendered["status"]), ("req-123", run_id, 404))
                    self.assertNotIn(tenant, json.dumps(rendered))
                    self.assertNotIn("Bearer", json.dumps(rendered))
                    self.assertEqual(rendered["route"], "/v1/playground/runs/{run_id}")

                    # Metrics are public, bounded and free of tenant/run identifiers.
                    text = client.get("/metrics").text
                    self.assertIn('idp_http_requests_total{method="GET",route="/v1/playground/runs/{run_id}",status="4xx"}', text)
                    self.assertNotIn(tenant, text)
                    self.assertNotIn(run_id, text)

                    # Retention: admin-only, append-only, latest policy wins, legal hold blocks purge eligibility.
                    body = {"record_class": "ROUTING", "retention_days": 30, "legal_hold": False, "reason": "policy v1"}
                    self.assertEqual(client.post("/v1/retention-policies", json=body, headers=reviewer).status_code, 403)
                    self.assertEqual(client.post("/v1/retention-policies", json={**body, "retention_days": 0}, headers=admin).status_code, 422)
                    self.assertEqual(client.post("/v1/retention-policies", json={**body, "record_class": "SECRETS"}, headers=admin).status_code, 422)
                    self.assertEqual(client.post("/v1/retention-policies", json=body, headers=admin).status_code, 202)
                    self.assertEqual(client.post("/v1/retention-policies", json={**body, "retention_days": 90, "legal_hold": True,
                                                                                  "reason": "litigation"}, headers=admin).status_code, 202)
                    shown = client.get("/v1/retention-policies", headers=reviewer).json()
                    (policy,) = shown["policies"]
                    self.assertEqual((policy["retention_days"], policy["legal_hold"]), (90, True))
                    self.assertEqual(shown["report"][0]["purge_eligible"], 0)
                    self.assertEqual(shown["report"][0]["action"], "report_only")
                    self.assertEqual(client.get("/v1/retention-policies", headers=foreign).json()["policies"], [])

                    # Audit export is admin-only, tenant-scoped and tamper-evident.
                    client.post("/v1/learning-freeze", json={"action": "FREEZE", "reason": "audit drill"},
                                headers={**admin, "Idempotency-Key": uuid4().hex})
                    self.assertEqual(client.get("/v1/audit/export", headers=reviewer).status_code, 403)
                    export = client.get("/v1/audit/export", headers=admin)
                    self.assertEqual(export.headers["content-type"].split(";")[0], "application/x-ndjson")
                    lines = export.text.splitlines()
                    self.assertTrue(verify_audit_chain(lines))
                    tables = [json.loads(line).get("table") for line in lines[:-1]]
                    self.assertEqual(sorted(set(tables)), ["learning_freezes", "retention_policies"])
                    self.assertNotIn(other, export.text)
                    swapped = [lines[1], lines[0], *lines[2:]]
                    self.assertFalse(verify_audit_chain(swapped))
                    self.assertFalse(verify_audit_chain(lines[:1] + lines[2:]))
                    edited = json.loads(lines[0])
                    edited["record"]["reason"] = "forged"
                    self.assertFalse(verify_audit_chain([json.dumps(edited), *lines[1:]]))
                    other_export = client.get("/v1/audit/export", headers=foreign).text
                    self.assertNotIn(tenant, other_export)

                    # Recovery report is read-only, admin-only and tenant-scoped.
                    self.assertEqual(client.get("/v1/ops/recovery", headers=reviewer).status_code, 403)
                    recovery = client.get("/v1/ops/recovery", headers=admin).json()
                    self.assertEqual(set(recovery), {"stale_runs", "unpublished_outbox", "guidance"})

                with psycopg.connect(self.database_url) as connection:
                    for statement in ("UPDATE retention_policies SET retention_days=1", "DELETE FROM retention_policies"):
                        with self.assertRaisesRegex(Exception, "append-only"):
                            connection.execute(statement)
                        connection.rollback()
            finally:
                get_settings.cache_clear()


for _name in [n for n in dir(_playground.PlaygroundAcceptanceTests) if n.startswith("test_")]:
    setattr(OpsAcceptanceTests, _name, None)


if __name__ == "__main__":
    unittest.main()

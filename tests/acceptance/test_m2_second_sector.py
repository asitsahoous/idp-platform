"""M2 gate: a second sector runs through the same worker with no platform change.

Named gate: ``test_m2_gate_insurance_and_trade_finance_complete_through_the_same_worker``.
"""

from __future__ import annotations

import json
from uuid import uuid4

from idp_platform.domains.registry import resolve_type_snapshot
from idp_platform.runtime.worker import LocalWorker
from idp_platform.storage.artifact_store import ArtifactRef, LocalFilesystemArtifactStore

from tests.acceptance import test_m0_durability as _m0


class M2SecondSectorGate(_m0.M0DurabilityAcceptanceTests):
    def _run_to_completion(self, sector: str, document_type: str):
        run_id = self.repository.submit_package(self._worker_submission(sector, document_type)).run_id
        with self.pool.connection() as connection:
            connection.execute(
                "UPDATE outbox_events SET published_at=now() WHERE aggregate_id<>%s AND published_at IS NULL", (run_id,))
        self.assertTrue(LocalWorker(self.settings, owner_id=f"m2-gate-{uuid4().hex[:6]}").run_once())
        return run_id, self.repository.get_package_by_id(run_id)

    def test_m2_gate_insurance_and_trade_finance_complete_through_the_same_worker(self) -> None:
        results = {}
        for sector, document_type in (("insurance", "certificate_of_insurance"), ("trade_finance", "commercial_invoice")):
            run_id, package = self._run_to_completion(sector, document_type)
            self.assertEqual(package["status"], "COMPLETED", (sector, package))
            self.assertEqual((package["sector_id"], package["document_type_id"]), (sector, document_type))
            snapshot = resolve_type_snapshot(sector, document_type, "v1")
            self.assertEqual(package["type_digest"], snapshot.digest)  # each sector pins its own type snapshot
            manifest_ref = next(
                e["payload"] for e in reversed(self.repository.list_events("acceptance-tenant", run_id))
                if "manifest_artifact_id" in e["payload"])
            raw = LocalFilesystemArtifactStore(self.settings.artifact_root).get_by_digest(
                manifest_ref["manifest_artifact_id"], manifest_ref["manifest_sha256"])
            manifest = json.loads(raw)
            self.assertIn(manifest["acceptance_state"], {"AUTO_ACCEPTED", "REVIEW_REQUIRED"})
            results[sector] = (package["graph_version"], snapshot.digest)
        # Same runtime graph build for both sectors; different type snapshots.
        self.assertEqual(results["insurance"][0], results["trade_finance"][0])
        self.assertNotEqual(results["insurance"][1], results["trade_finance"][1])


for _name in [n for n in dir(_m0.M0DurabilityAcceptanceTests) if n.startswith("test_")]:
    setattr(M2SecondSectorGate, _name, None)
setattr(M2SecondSectorGate, "test_m2_gate_insurance_and_trade_finance_complete_through_the_same_worker",
        M2SecondSectorGate.__dict__["test_m2_gate_insurance_and_trade_finance_complete_through_the_same_worker"])
del _name

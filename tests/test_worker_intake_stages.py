from __future__ import annotations

import json
import unittest
from pathlib import Path
from uuid import uuid4

from idp_platform.contracts.packet import StageDisposition
from idp_platform.runtime.worker_intake_stages import (
    evaluate_worker_intake_stages,
    record_worker_intake_stages,
)


class _Events:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    def event_exists(self, _run_id, event_type: str) -> bool:
        return any(item[0] == event_type for item in self.events)

    def append_fenced_event(self, _run_id, _token, _generation, event_type, payload, **_) -> bool:
        self.events.append((event_type, payload))
        return True


class WorkerIntakeStageTests(unittest.TestCase):
    def test_mixed_pages_never_confirms_single_segment(self) -> None:
        artifact = {
            "artifact_id": "mixed",
            "source_sha256": "0" * 64,
            "pages": [{"page_number": 1}, {"page_number": 2}],
            "elements": [
                {"page": 1, "text": "Invoice No: 1\nInvoice Total: 5\nSeller: x"},
                {"page": 2, "text": "Packing List No: 1\nBeneficiary: y"},
            ],
        }
        outcome = evaluate_worker_intake_stages(artifact, pinned_document_type_id="commercial_invoice")
        self.assertFalse(outcome.segmentation_confirmed)
        self.assertEqual(len(outcome.proposed_segments), 2)

    def test_record_is_idempotent(self) -> None:
        fixture = (
            Path(__file__).resolve().parent.parent
            / "src/idp_platform/domains/trade_finance/commercial_invoice/v1/fixture_parse_artifact.json"
        )
        artifact = json.loads(fixture.read_text(encoding="utf-8"))
        repo = _Events()
        run_id = uuid4()
        first = record_worker_intake_stages(
            repo, run_id=run_id, fencing_token=uuid4(), generation=1,
            parse_artifact=artifact, pinned_document_type_id="commercial_invoice",
        )
        second = record_worker_intake_stages(
            repo, run_id=run_id, fencing_token=uuid4(), generation=1,
            parse_artifact=artifact, pinned_document_type_id="commercial_invoice",
        )
        self.assertTrue(first.segmentation_confirmed)
        self.assertEqual(first.classification_disposition, StageDisposition.KNOWN)
        self.assertEqual(second.pinned_type_matches, True)
        self.assertEqual(len(repo.events), 2)


if __name__ == "__main__":
    unittest.main()

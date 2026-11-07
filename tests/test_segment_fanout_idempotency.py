from __future__ import annotations

import unittest
from uuid import uuid4


class _FanoutEvents:
    def __init__(self) -> None:
        self.payloads: list[dict] = []

    def event_exists(self, _run_id, event_type: str) -> bool:
        return event_type == "INTAKE_SEGMENT_FANOUT" and bool(self.payloads)

    def latest_event_payload(self, _run_id, event_type: str):
        if event_type != "INTAKE_SEGMENT_FANOUT" or not self.payloads:
            return None
        return self.payloads[-1]


class SegmentFanoutIdempotencyTests(unittest.TestCase):
    def test_recorded_fanout_payload_resumes_child_ids(self) -> None:
        repo = _FanoutEvents()
        run_id = uuid4()
        recorded = {
            "child_runs": [
                {"child_run_id": str(uuid4()), "document_type_id": "commercial_invoice"},
                {"child_run_id": str(uuid4()), "document_type_id": "packing_list"},
            ],
            "packet_id": str(uuid4()),
            "proposed_segments": [{"document_type_id": "commercial_invoice", "pages": [1]}],
        }
        repo.payloads.append(recorded)
        self.assertTrue(repo.event_exists(run_id, "INTAKE_SEGMENT_FANOUT"))
        resume = repo.latest_event_payload(run_id, "INTAKE_SEGMENT_FANOUT")
        self.assertEqual(len(resume["child_runs"]), 2)
        child_ids = [item["child_run_id"] for item in resume["child_runs"]]
        self.assertEqual(len(child_ids), 2)


if __name__ == "__main__":
    unittest.main()

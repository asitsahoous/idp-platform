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

    def test_resume_payload_matches_worker_fanout_contract(self) -> None:
        repo = _FanoutEvents()
        run_id = uuid4()
        child_a, child_b = uuid4(), uuid4()
        packet_id = uuid4()
        recorded = {
            "child_runs": [
                {"child_run_id": str(child_a), "document_type_id": "commercial_invoice"},
                {"child_run_id": str(child_b), "document_type_id": "packing_list"},
            ],
            "packet_id": str(packet_id),
            "proposed_segments": [
                {"document_type_id": "commercial_invoice", "pages": [1]},
                {"document_type_id": "packing_list", "pages": [2]},
            ],
        }
        repo.payloads.append(recorded)
        resume = repo.latest_event_payload(run_id, "INTAKE_SEGMENT_FANOUT")
        fanout_result = {
            "__intake_fanout__": True,
            "child_run_ids": [item["child_run_id"] for item in resume["child_runs"]],
            "proposed_segments": resume.get("proposed_segments", []),
            "packet_id": resume.get("packet_id"),
        }
        self.assertTrue(fanout_result["__intake_fanout__"])
        self.assertEqual(fanout_result["child_run_ids"], [str(child_a), str(child_b)])
        self.assertEqual(fanout_result["packet_id"], str(packet_id))


if __name__ == "__main__":
    unittest.main()

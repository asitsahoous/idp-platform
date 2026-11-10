from __future__ import annotations

import unittest

from idp_platform.contracts.packet import StageDisposition
from idp_platform.runtime.onboarding_field_proposal import mine_label_value_fields
from idp_platform.runtime.packet_stages import best_effort_extraction, classify, propose_document_type
from idp_platform.runtime.type_onboarding import infer_document_title, suggest_type_markers
from idp_platform.domains.document_types import classification_markers


def _artifact(lines: list[str]) -> dict:
    text = "\n".join(lines)
    return {
        "artifact_id": "a1",
        "source_sha256": "0" * 64,
        "pages": [{"page_number": 1}],
        "elements": [
            {"element_id": "e1", "page": 1, "kind": "text_block", "text": text, "bbox": [0, 0, 10, 10]},
        ],
    }


class TypeInferenceTests(unittest.TestCase):
    def test_cv_heading_becomes_curriculum_vitae(self):
        type_id, display = infer_document_title(["Curriculum Vitae Jane Doe", "Work Experience"])
        self.assertEqual(type_id, "curriculum_vitae")
        self.assertEqual(display, "Resume")

    def test_person_names_do_not_become_the_type_id(self):
        type_id, _display = infer_document_title(["Jane Doe", "Software Engineer at Acme"])
        self.assertNotIn("jane", type_id)
        self.assertNotEqual(type_id, "jane_doe")

    def test_markers_meet_min_evidence(self):
        text = "curriculum vitae\nwork experience: engineer\neducation: bsc"
        markers = suggest_type_markers(text, "curriculum_vitae", "Resume")
        self.assertGreaterEqual(len(markers), 2)


class ProposalTests(unittest.TestCase):
    def test_unknown_cv_proposal_uses_resume_type(self):
        artifact = _artifact([
            "Curriculum Vitae",
            "Name: Jane Doe",
            "Email: jane@example.com",
            "Work Experience: Engineer",
        ])
        result = classify("curriculum vitae\nname: jane doe", tuple(sorted(classification_markers())))
        self.assertNotEqual(result.disposition, StageDisposition.KNOWN)
        proposal = propose_document_type(artifact, result)
        self.assertEqual(proposal["proposed_type_id"], "curriculum_vitae")
        self.assertEqual(proposal["proposed_display_name"], "Resume")
        self.assertGreaterEqual(len(proposal["suggested_markers"]), 2)
        self.assertEqual(proposal["runtime_mutation"], "none")

    def test_warehouse_receipt_proposal_stays_stable(self):
        artifact = _artifact(["WAREHOUSE RECEIPT", "Storage ticket"])
        result = classify("warehouse receipt\nstorage ticket", tuple(sorted(classification_markers())))
        proposal = propose_document_type(artifact, result)
        self.assertEqual(proposal["proposed_type_id"], "warehouse_receipt")


class FieldProposalTests(unittest.TestCase):
    def test_label_value_miner_and_best_effort_payload(self):
        artifact = _artifact([
            "Curriculum Vitae",
            "Name: Jane Doe",
            "Email: jane@example.com",
            "Work Experience: Engineer",
        ])
        mined = mine_label_value_fields(artifact)
        ids = {item["field_id"] for item in mined}
        self.assertIn("name", ids)
        self.assertIn("email", ids)
        effort = best_effort_extraction(artifact)
        self.assertEqual(effort["acceptance_state"], "REVIEW_REQUIRED")
        self.assertFalse(effort["auto_accepted"])
        self.assertEqual(effort["field_proposal_source"], "deterministic")
        self.assertGreaterEqual(len(effort["proposed_fields"]), 2)
        self.assertIn("curriculum", effort["reading_order_text"])


if __name__ == "__main__":
    unittest.main()

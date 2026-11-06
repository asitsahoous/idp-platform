from __future__ import annotations

import json
import unittest
from pathlib import Path
from uuid import uuid4

from idp_platform.contracts.packet import DocumentStage, StageDisposition
from idp_platform.runtime.packet_stages import classify, execute_stages, page_texts, split_pages

DOMAINS = Path(__file__).resolve().parent.parent / "src" / "idp_platform" / "domains"
ALL = ("bill_of_lading", "commercial_invoice", "certificate_of_origin", "insurance_document", "packing_list")


def _fixture(sector: str, doc_type: str) -> dict:
    return json.loads((DOMAINS / sector / doc_type / "v1" / "fixture_parse_artifact.json").read_text(encoding="utf-8"))


class _Recorder:
    def __init__(self):
        self.submissions = []

    def record_document_stage(self, submission):
        self.submissions.append(submission)

        class _R:
            stage_record_id = uuid4()
        return _R()


class PacketStageTests(unittest.TestCase):
    def test_every_registered_fixture_classifies_to_its_own_type(self):
        for doc_type in ALL:
            text = "\n".join(page_texts(_fixture("trade_finance", doc_type)).values())
            result = classify(text, ALL)
            self.assertEqual((result.disposition, result.document_type_id), (StageDisposition.KNOWN, doc_type), doc_type)
        coi = classify("\n".join(page_texts(_fixture("insurance", "certificate_of_insurance")).values()),
                       ("certificate_of_insurance", "insurance_document"))
        self.assertEqual(coi.document_type_id, "certificate_of_insurance")

    def test_weak_competing_or_empty_evidence_never_selects_a_type(self):
        self.assertEqual(classify("", ALL).disposition, StageDisposition.UNKNOWN)
        self.assertEqual(classify("invoice no 5", ALL).disposition, StageDisposition.UNKNOWN)  # one marker only
        mixed = classify("invoice no 1 invoice total seller packing list beneficiary", ALL)
        self.assertEqual(mixed.disposition, StageDisposition.KNOWN)  # clear winner on evidence
        tie = classify("invoice no 1 invoice total packing list beneficiary", ("commercial_invoice", "packing_list"))
        self.assertEqual((tie.disposition, tie.document_type_id), (StageDisposition.AMBIGUOUS, None))
        self.assertEqual(set(tie.candidates), {"commercial_invoice", "packing_list"})
        self.assertTrue(tie.reason_code)

    def test_splitter_proposes_boundaries_and_fails_closed_without_evidence(self):
        invoice = "invoice no 1\ninvoice total\nseller"
        packing = "packing list\nbeneficiary"
        segments, failure = split_pages({1: invoice, 2: "continuation text", 3: packing}, ALL)
        self.assertIsNone(failure)
        self.assertEqual([(s["document_type_id"], s["pages"]) for s in segments],
                         [("commercial_invoice", [1, 2]), ("packing_list", [3])])
        self.assertEqual(split_pages({1: "no markers here"}, ALL)[1], "leading_page_without_type_evidence")
        self.assertEqual(split_pages({}, ALL)[1], "no_pages")

    def test_execute_records_known_stages_for_a_single_document_and_is_replay_safe(self):
        artifact = _fixture("trade_finance", "commercial_invoice")
        repo = _Recorder()
        args = dict(tenant_id="t", packet_id=uuid4(), packet_document_id=uuid4(), parse_artifact=artifact,
                    original_pages=(1,), candidates=ALL)
        outcome = execute_stages(repo, **args)
        classification, segmentation = repo.submissions
        self.assertEqual((classification.stage, classification.disposition, classification.document_type_id),
                         (DocumentStage.CLASSIFICATION, StageDisposition.KNOWN, "commercial_invoice"))
        self.assertEqual((segmentation.disposition, segmentation.resolved_pages), (StageDisposition.KNOWN, (1,)))
        self.assertTrue(outcome["segmentation_confirmed"])
        self.assertIs(classification.provenance["model_call"], False)
        execute_stages(repo, **args)  # deterministic keys: replays hit the same idempotency keys
        self.assertEqual([s.idempotency_key for s in repo.submissions[:2]], [s.idempotency_key for s in repo.submissions[2:]])

    def test_execute_leaves_multi_document_or_unknown_ranges_unresolved(self):
        artifact = {"artifact_id": "a", "source_sha256": "0" * 64, "pages": [{"page_number": 1}, {"page_number": 2}],
                    "elements": [
                        {"page": 1, "text": "Invoice No: 1\nInvoice Total: 5\nSeller: x"},
                        {"page": 2, "text": "Packing List No: 1\nBeneficiary: y"}]}
        repo = _Recorder()
        outcome = execute_stages(repo, tenant_id="t", packet_id=uuid4(), packet_document_id=uuid4(),
                                 parse_artifact=artifact, original_pages=(1, 2), candidates=ALL)
        _, segmentation = repo.submissions
        self.assertEqual((segmentation.disposition, segmentation.resolved_pages), (StageDisposition.UNKNOWN, ()))
        self.assertEqual(segmentation.reason_code, "multiple_document_boundaries_detected")
        self.assertEqual(len(outcome["proposed_segments"]), 2)
        blank = {"artifact_id": "b", "source_sha256": "1" * 64, "pages": [{"page_number": 1}], "elements": []}
        repo = _Recorder()
        execute_stages(repo, tenant_id="t", packet_id=uuid4(), packet_document_id=uuid4(), parse_artifact=blank,
                       original_pages=(1,), candidates=ALL)
        self.assertEqual([s.disposition for s in repo.submissions], [StageDisposition.UNKNOWN, StageDisposition.UNKNOWN])


if __name__ == "__main__":
    unittest.main()


class DocumentaryCreditTests(unittest.TestCase):
    CREDIT = ("Irrevocable Documentary Credit\nApplicant: Example Importer Ltd\nBeneficiary: Example Exporter Co\n"
              "Credit Amount: USD 100,000.00\nExpiry Date: 2027-03-31").lower()

    def test_the_credit_is_recognised_but_never_extractable(self):
        from idp_platform.runtime.packet_stages import MARKERS, extraction_registered
        result = classify(self.CREDIT, tuple(sorted(MARKERS)))
        self.assertEqual((result.disposition, result.document_type_id), (StageDisposition.KNOWN, "documentary_credit"))
        self.assertFalse(extraction_registered("documentary_credit"))
        self.assertFalse(extraction_registered(None))
        for registered in ALL:
            self.assertTrue(extraction_registered(registered), registered)

    def test_credit_text_is_not_mistaken_for_a_presentation_document(self):
        from idp_platform.runtime.packet_stages import MARKERS
        scores = classify(self.CREDIT, tuple(sorted(MARKERS))).scores
        self.assertTrue(all(score < 2 for type_id, score in scores.items() if type_id != "documentary_credit"), scores)

    def test_a_credit_fragment_with_one_marker_stays_unknown(self):
        from idp_platform.runtime.packet_stages import MARKERS
        result = classify("expiry date: tomorrow", tuple(sorted(MARKERS)))
        self.assertEqual(result.disposition, StageDisposition.UNKNOWN)

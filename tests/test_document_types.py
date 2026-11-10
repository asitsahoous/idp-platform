from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from idp_platform.contracts.learning import CandidateKind
from idp_platform.contracts.packet import StageDisposition
from idp_platform.domains import document_types as dt
from idp_platform.domains.registry import registered_document_types
from idp_platform.runtime.packet_stages import (
    MARKERS,
    best_effort_extraction,
    classify,
    observed_element_kinds,
    page_texts,
    propose_document_type,
)

DOMAINS = Path(__file__).resolve().parent.parent / "src" / "idp_platform" / "domains"
MODELED_TF = ("commercial_invoice", "bill_of_lading", "packing_list", "certificate_of_origin", "insurance_document")


def _fixture(sector: str, doc_type: str) -> dict:
    return json.loads((DOMAINS / sector / doc_type / "v1" / "fixture_parse_artifact.json").read_text(encoding="utf-8"))


class RegistryIntegrityTests(unittest.TestCase):
    def test_type_ids_are_unique_and_every_marker_is_nonempty(self):
        ids = [p.type_id for p in dt.all_document_types()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 70)
        self.assertEqual(len(dt.modeled_document_types()), 6)
        self.assertEqual(len(dt.recognized_only_document_types()), 64)
        for p in dt.all_document_types():
            if p.type_id != "unclassified":
                self.assertTrue(p.markers, p.type_id)
            self.assertIn(p.status, {"modeled", "recognized"}, p.type_id)

    def test_markers_drive_the_classifier_universe(self):
        self.assertEqual(MARKERS, dt.classification_markers())

    def test_every_extraction_binding_has_a_modeled_profile(self):
        # Every registered (extractable) type must be declared and marked "modeled".
        for type_id in registered_document_types():
            self.assertIn(type_id, dt.modeled_document_types(), type_id)

    def test_document_type_candidate_kind_exists(self):
        self.assertEqual(CandidateKind.DOCUMENT_TYPE.value, "DOCUMENT_TYPE")


class ClassificationCoverageTests(unittest.TestCase):
    ALL = tuple(sorted(MARKERS))

    def test_modeled_trade_finance_fixtures_classify_to_themselves_against_full_universe(self):
        for doc_type in MODELED_TF:
            texts = page_texts(_fixture("trade_finance", doc_type))
            text = "\n".join(texts[p] for p in sorted(texts))
            result = classify(text, self.ALL)
            self.assertEqual((result.disposition, result.document_type_id),
                             (StageDisposition.KNOWN, doc_type), f"{doc_type}: {result.scores}")

    def test_recognized_only_types_classify_but_are_not_extractable(self):
        cases = {
            "certificate_of_analysis": "CERTIFICATE OF ANALYSIS\nAnalytical Details\nLot No: L2305A-45\nAssay result",
            "inspection_certificate": "INSPECTION CERTIFICATE\nInspection performed\nCertificate of Inspection",
            "performance_guarantee": "PERFORMANCE GUARANTEE\nThis performance bond is issued",
            "air_waybill": "AIR WAYBILL\nAWB 123\nAirport of Departure: KUL",
        }
        from idp_platform.runtime.packet_stages import extraction_registered
        for type_id, text in cases.items():
            result = classify(text.lower(), self.ALL)
            self.assertEqual((result.disposition, result.document_type_id),
                             (StageDisposition.KNOWN, type_id), f"{type_id}: {result.scores}")
            self.assertFalse(extraction_registered(type_id), type_id)

    def test_stack_gap_types_classify_known_against_full_universe(self):
        cases = {
            "lc_application": "documentary credit / letter of credit application\nlc application",
            "bid_tender_guarantee": "tender bond (bid bond)\ntender no: rfq-1",
            "delivery_note": "delivery note\nbon de livraison\nthis delivery note",
            "terms_and_conditions": "terms and conditions\nterms & conditions",
            "email_copy": "email copy\ne-mail copy",
            "fax_copy": "fax copy\nfax transmission",
        }
        for type_id, text in cases.items():
            result = classify(text, self.ALL)
            self.assertEqual((result.disposition, result.document_type_id),
                             (StageDisposition.KNOWN, type_id), f"{type_id}: {result.scores}")

    def test_delivery_order_and_note_do_not_steal_each_other(self):
        order = classify("delivery order\nplease deliver the cargo", self.ALL)
        note = classify("delivery note\nbon de livraison", self.ALL)
        self.assertEqual((order.disposition, order.document_type_id),
                         (StageDisposition.KNOWN, "delivery_order"), order.scores)
        self.assertEqual((note.disposition, note.document_type_id),
                         (StageDisposition.KNOWN, "delivery_note"), note.scores)

    def test_tender_invitation_stays_tender_document_not_bid_bond(self):
        result = classify("invitation to bid\ninvitation to tender\ntender invitation", self.ALL)
        self.assertEqual((result.disposition, result.document_type_id),
                         (StageDisposition.KNOWN, "tender_document"), result.scores)


class NewTypeLearningTests(unittest.TestCase):
    def test_unknown_document_yields_an_onboarding_proposal_with_element_kinds(self):
        artifact = {
            "artifact_id": "a1", "source_sha256": "0" * 64,
            "pages": [{"page_number": 1}],
            "elements": [
                {"element_id": "e1", "page": 1, "kind": "text_block", "text": "WAREHOUSE RECEIPT\nStorage ticket"},
                {"element_id": "e2", "page": 1, "kind": "table", "rows": []},
                {"element_id": "e3", "page": 1, "kind": "signature_region", "text": "PRESENT"},
            ],
        }
        result = classify("warehouse receipt\nstorage ticket", tuple(sorted(MARKERS)))
        self.assertNotEqual(result.disposition, StageDisposition.KNOWN)
        proposal = propose_document_type(artifact, result)
        self.assertIsNotNone(proposal)
        self.assertEqual(proposal["observed_element_kinds"], ["Text", "Table", "Presence"])
        self.assertIn("warehouse", proposal["salient_terms"])
        self.assertEqual(proposal["stack"], "non_identified_idp")
        self.assertEqual(proposal["runtime_mutation"], "none")
        self.assertEqual(proposal["proposed_type_id"], "warehouse_receipt")
        self.assertGreaterEqual(len(proposal.get("suggested_markers") or []), 2)

    def test_best_effort_extraction_is_review_only(self):
        artifact = {
            "pages": [{"page_number": 1}],
            "elements": [
                {"element_id": "e1", "page": 1, "kind": "text_block", "text": "Curriculum Vitae Jane Doe"},
            ],
        }
        effort = best_effort_extraction(artifact)
        self.assertEqual(effort["stack"], "non_identified_idp")
        self.assertEqual(effort["acceptance_state"], "REVIEW_REQUIRED")
        self.assertFalse(effort["auto_accepted"])
        self.assertIn("curriculum", effort["reading_order_text"])
        self.assertEqual(effort["element_count"], 1)
        self.assertIn("proposed_fields", effort)
        self.assertFalse(effort["auto_accepted"])

    def test_known_document_yields_no_proposal(self):
        text = "invoice no: 1\ninvoice total: usd 5\nseller: acme"
        result = classify(text, tuple(sorted(MARKERS)))
        self.assertEqual(result.document_type_id, "commercial_invoice")
        self.assertIsNone(propose_document_type({"elements": []}, result))

    def test_observed_element_kinds_map_to_platform_vocabulary(self):
        artifact = {"elements": [
            {"kind": "text_block"}, {"kind": "mark_region"}, {"kind": "handwriting_region"},
            {"kind": "stamp_region"}, {"kind": "text_block"},
        ]}
        self.assertEqual(observed_element_kinds(artifact), ("Text", "CheckboxMarks", "Handwriting", "Presence"))


class ScaffoldTests(unittest.TestCase):
    def test_scaffold_writes_a_resolvable_pack_skeleton(self):
        import sys
        from importlib import import_module

        scaffold = import_module("scripts.scaffold_document_type") if "scripts" in sys.modules else None
        # Load the script module from file (scripts/ is not a package).
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_scaffold", Path(__file__).resolve().parent.parent / "scripts" / "scaffold_document_type.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with TemporaryDirectory() as tmp:
            proposal = {"observed_element_kinds": ["Text", "Table", "Presence"], "salient_terms": ["warehouse", "receipt"]}
            prop_path = Path(tmp) / "proposal.json"
            prop_path.write_text(json.dumps(proposal))
            argv = ["--type-id", "warehouse_receipt", "--display-name", "Warehouse Receipt",
                    "--from-proposal", str(prop_path), "--out", str(Path(tmp) / "onboarding")]
            import sys as _sys
            old = _sys.argv
            _sys.argv = ["scaffold", *argv]
            try:
                self.assertEqual(mod.main(), 0)
            finally:
                _sys.argv = old
            pack = Path(tmp) / "onboarding" / "trade_finance" / "warehouse_receipt" / "v1"
            self.assertTrue((pack / "schema.json").is_file())
            schema = json.loads((pack / "schema.json").read_text())
            self.assertEqual(schema["type_id"], "warehouse_receipt")
            self.assertEqual(json.loads((pack / "element_contract.json").read_text())["contract_version"], "1")
            for cell in ("text", "table", "presence"):
                rec = json.loads((pack / "cells" / f"{cell}.json").read_text())
                self.assertEqual(rec["document_type_id"], "warehouse_receipt")
                self.assertIsInstance(rec["guidance"], list)
                self.assertTrue(all(isinstance(g, str) and g.strip() for g in rec["guidance"]))
            self.assertTrue((pack / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()

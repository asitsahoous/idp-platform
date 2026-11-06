"""Contracts for bounded narrative and handwriting extraction mechanics."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.contracts.base import ArtifactRef
from idp_platform.domains.registry import resolve_domain_binding, resolve_element_snapshot_refs
from idp_platform.elements.executors import (
    ElementExecutionError,
    extract_free_text,
    transcribe_handwriting,
)
from idp_platform.providers.domain_harness import create_domain_harness
from idp_platform.providers.parser_gateway import SavedParseArtifactParser
from idp_platform.runtime.pipeline import _quote_is_in_element


def _artifact() -> dict:
    return {
        "artifact_id": "parse-free-hand-1",
        "source_artifact_id": "source-free-hand-1",
        "source_sha256": "a" * 64,
        "pages": [{"page_number": 1, "width": 100, "height": 100,
                   "coordinate_system": "image_pixels", "rotation": 0}],
        "elements": [
            {"element_id": "note-1", "page": 1, "bbox": [1, 1, 50, 10],
             "kind": "text_block", "text": "First sentence."},
            {"element_id": "note-2", "page": 1, "bbox": [1, 11, 50, 20],
             "kind": "text_block", "text": "Second sentence."},
            {"element_id": "hand-1", "page": 1, "bbox": [1, 25, 80, 50],
             "kind": "handwriting_region", "lines": [
                 {"line_id": "hand-line-1", "reading_order": 1, "bbox": [2, 27, 70, 35],
                  "text": "Legible note", "confidence": 0.95},
                 {"line_id": "hand-line-2", "reading_order": 2, "bbox": [2, 37, 70, 45],
                  "text": "Uncertain note", "confidence": 0.40},
             ]},
        ],
    }


class FreeTextHandwritingExecutorTests(unittest.TestCase):
    def test_free_text_retains_configured_span_order_and_evidence(self) -> None:
        result = extract_free_text(_artifact(), ["note-2", "note-1"], max_spans=2)
        self.assertEqual([span.text for span in result.spans], ["Second sentence.", "First sentence."])
        self.assertEqual(result.spans[0].evidence["element_id"], "note-2")

    def test_free_text_missing_wrong_kind_duplicate_and_bounds_fail_closed(self) -> None:
        with self.assertRaisesRegex(ElementExecutionError, "missing"):
            extract_free_text(_artifact(), ["missing"], max_spans=1)
        with self.assertRaisesRegex(ElementExecutionError, "not a text block"):
            extract_free_text(_artifact(), ["hand-1"], max_spans=1)
        with self.assertRaisesRegex(ElementExecutionError, "unique"):
            extract_free_text(_artifact(), ["note-1", "note-1"], max_spans=2)
        with self.assertRaisesRegex(ElementExecutionError, "1 to 64"):
            extract_free_text(_artifact(), ["note-1"], max_spans=0)

    def test_handwriting_abstains_per_line_below_cell_threshold(self) -> None:
        result = transcribe_handwriting(_artifact(), ["hand-1"], minimum_confidence=0.9)
        self.assertEqual(result.lines[0].text, "Legible note")
        self.assertFalse(result.lines[0].abstained)
        self.assertIsNone(result.lines[1].text)
        self.assertTrue(result.lines[1].abstained)
        self.assertEqual(result.lines[1].evidence["line_id"], "hand-line-2")

    def test_handwriting_source_kind_and_confidence_fail_closed(self) -> None:
        with self.assertRaisesRegex(ElementExecutionError, "not a handwriting region"):
            transcribe_handwriting(_artifact(), ["note-1"], minimum_confidence=0.9)
        bad = _artifact()
        bad["elements"][2]["lines"][0]["confidence"] = 2
        with self.assertRaisesRegex(ElementExecutionError, "invalid line"):
            transcribe_handwriting(bad, ["hand-1"], minimum_confidence=0.9)

    def test_parser_accepts_canonical_handwriting_and_rejects_duplicate_line_ids(self) -> None:
        source = ArtifactRef("parse-free-hand-1", "a" * 64, "application/vnd.idp.parse+json", 1)
        parser = SavedParseArtifactParser()
        self.assertEqual(parser.parse(source, json.dumps(_artifact()).encode())["elements"][2]["kind"], "handwriting_region")
        bad = _artifact()
        bad["elements"][2]["lines"][1]["line_id"] = "hand-line-1"
        with self.assertRaisesRegex(ValueError, "duplicate or invalid line_id"):
            parser.parse(source, json.dumps(bad).encode())

    def test_evidence_quote_is_grounded_in_the_canonical_handwriting_line(self) -> None:
        handwriting = _artifact()["elements"][2]
        self.assertTrue(_quote_is_in_element("Legible note", handwriting))
        self.assertFalse(_quote_is_in_element("invented text", handwriting))

    def test_certificate_lane_pins_new_platform_skills_and_executes_cells(self) -> None:
        binding = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        skills, cells = resolve_element_snapshot_refs(binding)
        self.assertTrue({"FreeText", "Handwriting"} <= {skill.element_kind for skill in skills})
        self.assertTrue({"FreeText", "Handwriting"} <= {cell.element_kind for cell in cells})
        fixture_path = (
            Path(__file__).parents[1] / "src" / "idp_platform" / "domains"
            / "insurance" / "certificate_of_insurance" / "v1" / "fixture_parse_artifact.json"
        )
        extracted = create_domain_harness(binding).extract(json.loads(fixture_path.read_text()))
        self.assertEqual(extracted["coverage_notes"]["normalized_value"].splitlines(), [
            "Coverage includes international carriage.", "Claims require notice within 30 days."
        ])
        self.assertEqual(extracted["underwriter_note"]["normalized_value"], "Reviewed by L. Patel")


if __name__ == "__main__":
    unittest.main()

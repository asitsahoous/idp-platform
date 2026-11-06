"""Checkbox and presence mechanics preserve uncertainty and evidence."""

from __future__ import annotations

import json
import unittest

from idp_platform.contracts.base import ArtifactRef
from idp_platform.elements.executors import (
    ElementExecutionError,
    classify_marks,
    detect_presence,
)
from idp_platform.providers.parser_gateway import SavedParseArtifactParser


class CheckboxPresenceExecutorTests(unittest.TestCase):
    @staticmethod
    def _artifact() -> dict:
        return {
            "elements": [
                {"element_id": "mark-checked", "kind": "mark_region", "page": 1,
                 "bbox": [1, 1, 4, 4], "mark_state": "checked", "confidence": 0.99},
                {"element_id": "mark-ambiguous", "kind": "mark_region", "page": 1,
                 "bbox": [5, 1, 8, 4], "mark_state": "ambiguous", "confidence": 0.51},
                {"element_id": "signature", "kind": "signature_region", "page": 2,
                 "bbox": [1, 1, 12, 8], "text": "A. Example"},
            ]
        }

    def test_checkbox_marks_preserve_state_and_region(self) -> None:
        results = classify_marks(self._artifact(), ["mark-checked", "mark-ambiguous"])
        self.assertEqual([item.state for item in results], ["checked", "ambiguous"])
        self.assertEqual(results[0].evidence["element_id"], "mark-checked")

    def test_presence_never_converts_ambiguous_marks_into_absence(self) -> None:
        result = detect_presence(
            self._artifact(), ["mark-ambiguous"], allowed_kinds=["mark_region"]
        )
        self.assertEqual(result.state, "ambiguous")
        self.assertEqual(result.evidence[0]["element_id"], "mark-ambiguous")

    def test_signature_presence_is_not_an_authenticity_claim(self) -> None:
        result = detect_presence(
            self._artifact(), ["signature"], allowed_kinds=["signature_region"]
        )
        self.assertEqual(result.state, "present")
        self.assertEqual(result.evidence[0]["quote"], "A. Example")

    def test_kind_mismatch_and_invalid_mark_fail_closed(self) -> None:
        with self.assertRaisesRegex(ElementExecutionError, "unexpected presence kind"):
            detect_presence(self._artifact(), ["signature"], allowed_kinds=["stamp_region"])
        bad = self._artifact()
        bad["elements"][0]["mark_state"] = "probably_checked"
        with self.assertRaisesRegex(ElementExecutionError, "invalid mark state"):
            classify_marks(bad, ["mark-checked"])

    def test_canonical_parser_accepts_mark_regions_and_rejects_invalid_states(self) -> None:
        document = {
            "artifact_id": "parse-1", "source_artifact_id": "source-1", "source_sha256": "a" * 64,
            "pages": [{"page_number": 1, "width": 100, "height": 100,
                       "coordinate_system": "image_pixels", "rotation": 0}],
            "elements": [{"element_id": "mark", "page": 1, "bbox": [1, 1, 5, 5],
                          "kind": "mark_region", "mark_state": "checked", "confidence": 0.8}],
        }
        source = ArtifactRef("parse-1", "a" * 64, "application/vnd.idp.parse+json", 1)
        parser = SavedParseArtifactParser()
        self.assertEqual(parser.parse(source, json.dumps(document).encode())["elements"][0]["mark_state"], "checked")
        document["elements"][0]["mark_state"] = "maybe"
        with self.assertRaisesRegex(ValueError, "invalid state"):
            parser.parse(source, json.dumps(document).encode())


if __name__ == "__main__":
    unittest.main()

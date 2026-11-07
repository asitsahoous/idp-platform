from __future__ import annotations

import unittest

from idp_platform.runtime.parse_artifact_slice import slice_parse_artifact


class ParseArtifactSliceTests(unittest.TestCase):
    def test_slice_retains_only_segment_pages(self) -> None:
        artifact = {
            "artifact_id": "parse-base",
            "source_artifact_id": "source-base",
            "source_sha256": "a" * 64,
            "pages": [
                {"page_number": 1, "width": 100, "height": 100, "coordinate_system": "image_pixels", "rotation": 0},
                {"page_number": 2, "width": 100, "height": 100, "coordinate_system": "image_pixels", "rotation": 0},
            ],
            "elements": [
                {"page": 1, "text": "invoice"},
                {"page": 2, "text": "packing"},
            ],
        }
        sliced = slice_parse_artifact(artifact, (2,))
        self.assertEqual([page["page_number"] for page in sliced["pages"]], [2])
        self.assertEqual(len(sliced["elements"]), 1)
        self.assertEqual(sliced["elements"][0]["text"], "packing")


if __name__ == "__main__":
    unittest.main()

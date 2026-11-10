from __future__ import annotations

import hashlib
import unittest

from idp_platform.contracts.base import ArtifactRef
from idp_platform.providers.parser_gateway import DoclingSandboxParser, ParserLimits, sniff_media_type


def _source(data: bytes, media_type: str = "application/octet-stream") -> ArtifactRef:
    return ArtifactRef("input/source", hashlib.sha256(data).hexdigest(), media_type, len(data))


class DoclingSandboxParserTests(unittest.TestCase):
    def test_sniff_accepts_only_recognized_binary_formats(self) -> None:
        self.assertEqual(sniff_media_type(b"%PDF-1.7\n"), "application/pdf")
        self.assertEqual(sniff_media_type(b"\x89PNG\r\n\x1a\nrest"), "image/png")
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            sniff_media_type(b"{\"looks\":\"like json\"}")

    def test_digest_mismatch_fails_before_sandbox_execution(self) -> None:
        content = b"%PDF-1.7\nnot-a-real-pdf"
        source = ArtifactRef("input/source", "0" * 64, "application/pdf", len(content))
        with self.assertRaisesRegex(ValueError, "digest"):
            DoclingSandboxParser().parse(source, content)

    def test_declared_type_mismatch_and_oversize_fail_closed(self) -> None:
        content = b"%PDF-1.7\nnot-a-real-pdf"
        with self.assertRaisesRegex(ValueError, "does not match"):
            DoclingSandboxParser().parse(_source(content, "image/png"), content)
        tiny = DoclingSandboxParser(ParserLimits(max_bytes=4))
        with self.assertRaisesRegex(ValueError, "byte limit"):
            tiny.parse(_source(content, "application/pdf"), content)

    def test_malformed_but_recognized_pdf_fails_safely(self) -> None:
        content = b"%PDF-1.7\nthis is not a valid PDF"
        with self.assertRaisesRegex(ValueError, "(could not parse|timed out)"):
            DoclingSandboxParser(ParserLimits(timeout_seconds=10)).parse(_source(content, "application/pdf"), content)

    def test_split_line_segments_breaks_combined_two_column_labels(self) -> None:
        from idp_platform.providers.docling_sandbox_worker import _split_line_segments

        segments = _split_line_segments(
            "Seller: MEDGLOVE MANUFACTURING SDN BHD Port of Loading: VANCOUVER (CAVAN)"
        )
        self.assertEqual(
            segments,
            [
                "Seller: MEDGLOVE MANUFACTURING SDN BHD",
                "Port of Loading: VANCOUVER (CAVAN)",
            ],
        )

    def test_declarative_fallback_extracts_docling_elements_without_fixture_ids(self) -> None:
        from idp_platform.domains.registry import resolve_domain_binding
        from idp_platform.providers.domain_harness import create_domain_harness

        docling_artifact = {
            "artifact_id": "parse-docling-0123456789abcdef",
            "source_artifact_id": "src-1",
            "source_sha256": "a" * 64,
            "pages": [
                {
                    "page_number": 1,
                    "width": 600,
                    "height": 842,
                    "coordinate_system": "image_pixels",
                    "rotation": 0,
                }
            ],
            "elements": [
                {"element_id": "docling-p1-t1", "page": 1, "bbox": [30, 50, 200, 70], "kind": "text_block", "text": "Invoice No: INV-2026-9042"},
                {"element_id": "docling-p1-t2", "page": 1, "bbox": [30, 80, 300, 100], "kind": "text_block", "text": "Seller: MEDGLOVE MANUFACTURING SDN BHD"},
                {"element_id": "docling-p1-t3", "page": 1, "bbox": [310, 50, 400, 70], "kind": "text_block", "text": "Currency: USD"},
                {"element_id": "docling-p1-t4", "page": 1, "bbox": [450, 300, 560, 320], "kind": "text_block", "text": "Total: USD 29,770.00"},
                {"element_id": "docling-p1-t5", "page": 1, "bbox": [310, 80, 550, 100], "kind": "text_block", "text": "Port of Loading: VANCOUVER (CAVAN)"},
                {"element_id": "docling-p1-t6", "page": 1, "bbox": [310, 110, 550, 130], "kind": "text_block", "text": "Port of Discharge: SINGAPORE (SGSIN)"},
            ],
        }
        binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
        extracted = create_domain_harness(binding).extract(docling_artifact)
        self.assertEqual(extracted["invoice_number"]["normalized_value"], "INV-2026-9042")
        self.assertEqual(extracted["beneficiary_name"]["normalized_value"], "MEDGLOVE MANUFACTURING SDN BHD")
        self.assertEqual(extracted["currency"]["normalized_value"], "USD")
        self.assertEqual(extracted["invoice_total"]["normalized_value"], "29770.00")
        self.assertEqual(extracted["port_of_loading"]["normalized_value"], "CAVAN")
        self.assertEqual(extracted["port_of_discharge"]["normalized_value"], "SGSIN")
        self.assertTrue(all(v["evidence"] and v["null_reason"] is None for v in extracted.values()))


if __name__ == "__main__":
    unittest.main()

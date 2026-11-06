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
        with self.assertRaisesRegex(ValueError, "(failed safely|timed out)"):
            DoclingSandboxParser(ParserLimits(timeout_seconds=10)).parse(_source(content, "application/pdf"), content)


if __name__ == "__main__":
    unittest.main()

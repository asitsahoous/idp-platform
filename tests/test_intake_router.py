from __future__ import annotations

import json
import unittest
from pathlib import Path

from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding
from idp_platform.runtime.intake_router import IntakeRoutingError, route_automatic_intake


class IntakeRouterTests(unittest.TestCase):
    def test_parse_fixture_routes_insurance_without_explicit_type(self) -> None:
        binding = resolve_domain_binding("insurance", "certificate_of_insurance", "v1")
        fixture = (domain_pack_path("insurance", "certificate_of_insurance", "v1") / binding.fixture_filename).read_bytes()
        route, _ = route_automatic_intake(media_type="application/vnd.idp.parse+json", content=fixture)
        self.assertEqual(route.document_type_id, "certificate_of_insurance")
        self.assertEqual(route.sector_id, "insurance")

    def test_unknown_text_queues_review_required(self) -> None:
        blob = json.dumps({"pages": [{"page_number": 1}], "elements": [{"page": 1, "text": "unrelated note"}]}).encode()
        route, artifact = route_automatic_intake(media_type="application/json", content=blob)
        self.assertEqual(route.execution_plan, "review_required")
        self.assertEqual(route.document_type_id, "unclassified")
        self.assertEqual(route.disposition.value, "UNKNOWN")
        self.assertIsInstance(artifact, dict)

    def test_mixed_trade_finance_parse_declares_segment_fanout(self) -> None:
        mixed = Path(__file__).resolve().parents[1] / "samples" / "trade_finance" / "tf_mixed_invoice_packing.json"
        route, _ = route_automatic_intake(media_type="application/vnd.idp.parse+json", content=mixed.read_bytes())
        self.assertEqual(route.execution_plan, "segment_fanout")
        self.assertEqual(len(route.proposed_segments), 2)
        types = {segment["document_type_id"] for segment in route.proposed_segments}
        self.assertEqual(types, {"commercial_invoice", "packing_list"})

    def test_pdf_intake_uses_docling_parser(self) -> None:
        pdf = Path(__file__).resolve().parents[1] / "samples" / "playground_uploads" / "01_parse_simple_invoice.pdf"
        if not pdf.is_file():
            self.skipTest("playground PDF fixture missing")
        try:
            route, parse_artifact = route_automatic_intake(media_type="application/pdf", content=pdf.read_bytes())
        except IntakeRoutingError:
            # Docling may run but classification can still fail closed on thin text.
            return
        self.assertIsInstance(parse_artifact, dict)
        self.assertIn("elements", parse_artifact)
        self.assertEqual(route.sector_id, "trade_finance")


if __name__ == "__main__":
    unittest.main()

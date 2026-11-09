from __future__ import annotations

import unittest

from idp_platform.providers.model_gateway import resolve_ollama_model_tag


class OllamaModelTagTests(unittest.TestCase):
    def test_maps_tier_profiles_to_configured_tags(self) -> None:
        self.assertEqual(
            resolve_ollama_model_tag(
                "local-ollama-structured-v1",
                default_model="qwen3.5:4b",
                structured_model="qwen3.5:4b",
                vision_model="qwen3.5-vl:4b",
            ),
            "qwen3.5:4b",
        )
        self.assertEqual(
            resolve_ollama_model_tag(
                "local-ollama-vision-v1",
                default_model="qwen3.5:4b",
                structured_model="qwen3.5:4b",
                vision_model="qwen3.5-vl:4b",
            ),
            "qwen3.5-vl:4b",
        )

    def test_falls_back_to_default_tag(self) -> None:
        self.assertEqual(
            resolve_ollama_model_tag(
                "local-ollama-structured-v1",
                default_model="qwen3.5:4b",
            ),
            "qwen3.5:4b",
        )

    def test_truncation_at_token_limit_raises_explicit_error(self) -> None:
        import io
        import json
        from unittest.mock import patch
        from idp_platform.providers.model_gateway import ModelRequest, OllamaModelGateway

        body = json.dumps(
            {
                "model": "qwen3.5:4b",
                "done_reason": "length",
                "message": {"content": '{"incomplete": '},
            }
        ).encode("utf-8")
        with patch("idp_platform.providers.model_gateway.urlopen", return_value=io.BytesIO(body)):
            gw = OllamaModelGateway(model="qwen3.5:4b", base_url="http://127.0.0.1:11434")
            req = ModelRequest(
                request_id="r1",
                idempotency_key="k1",
                model_profile="local-ollama-structured-v1",
                prompt_version="v1",
                input={"field_id": "invoice_number"},
            )
            with self.assertRaisesRegex(ValueError, "truncated at token limit"):
                gw.invoke(req)

    def test_docling_artifact_with_ollama_gateway_allocates_budget_and_grounds_evidence(self) -> None:
        from idp_platform.domains.registry import resolve_domain_binding
        from idp_platform.providers.domain_harness import create_domain_harness
        from idp_platform.providers.model_gateway import ModelRequest, ModelResponse

        class StubGateway:
            def __init__(self) -> None:
                self.requests: list[ModelRequest] = []

            def invoke(self, request: ModelRequest) -> ModelResponse:
                self.requests.append(request)
                fid = request.input["field_id"]
                values = {
                    "invoice_number": ("INV-2026-9042", "docling-p1-t1", "Invoice No: INV-2026-9042"),
                    "beneficiary_name": ("MEDGLOVE MANUFACTURING SDN BHD", "docling-p1-t2", "Seller: MEDGLOVE MANUFACTURING SDN BHD"),
                    "currency": ("USD", "docling-p1-t3", "Currency: USD"),
                    "invoice_total": ("USD 29,770.00", "docling-p1-t4", "Total: USD 29,770.00"),
                    "port_of_loading": ("VANCOUVER (CAVAN)", "docling-p1-t5", "Port of Loading: VANCOUVER (CAVAN)"),
                    "port_of_discharge": ("SINGAPORE (SGSIN)", "docling-p1-t6", "Port of Discharge: SINGAPORE (SGSIN)"),
                }
                val, eid, quote = values[fid]
                return ModelResponse(
                    request_id=request.request_id,
                    model_profile=request.model_profile,
                    output={
                        "normalized_value": val,
                        "confidence": 0.99,
                        "source_element_id": eid,
                        "quote": quote,
                    },
                    usage={"prompt_eval_count": "12", "eval_count": "8"},
                    provider_reference="ollama:qwen3.5:4b",
                )

        docling_artifact = {
            "artifact_id": "parse-docling-0123456789abcdef",
            "source_artifact_id": "src-1",
            "source_sha256": "b" * 64,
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
        gw = StubGateway()
        harness = create_domain_harness(binding, model_gateway=gw)
        extracted = harness.extract(docling_artifact)
        self.assertEqual(len(gw.requests), 6)
        self.assertEqual(extracted["invoice_total"]["normalized_value"], "29770.00")
        self.assertEqual(extracted["port_of_loading"]["normalized_value"], "CAVAN")
        self.assertEqual(extracted["port_of_discharge"]["normalized_value"], "SGSIN")
        self.assertTrue(all(d["tier"] == 1 for d in harness.routing_decisions()))


if __name__ == "__main__":
    unittest.main()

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


if __name__ == "__main__":
    unittest.main()

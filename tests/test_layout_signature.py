from __future__ import annotations

import json
import unittest

from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding
from idp_platform.runtime.layout_signature import LAYOUT_SIGNATURE_VERSION, layout_signature


class LayoutSignatureTests(unittest.TestCase):
    def test_same_template_different_values_share_signature(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
        artifact = json.loads((pack / binding.fixture_filename).read_text(encoding="utf-8"))
        first = layout_signature(artifact)
        mutated = json.loads(json.dumps(artifact))
        for element in mutated["elements"]:
            if isinstance(element.get("text"), str):
                element["text"] = element["text"] + "-CHANGED"
            if "element_id" in element:
                element["element_id"] = element["element_id"] + "x"
        self.assertEqual(layout_signature(mutated), first)
        self.assertEqual(len(first), 64)

    def test_reordering_elements_is_stable(self) -> None:
        binding = resolve_domain_binding("trade_finance", "bill_of_lading", "v1")
        pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
        artifact = json.loads((pack / binding.fixture_filename).read_text(encoding="utf-8"))
        original = layout_signature(artifact)
        artifact["elements"] = list(reversed(artifact["elements"]))
        self.assertEqual(layout_signature(artifact), original)

    def test_added_element_kind_changes_signature(self) -> None:
        artifact = {
            "elements": [
                {"kind": "text_block", "text": "A"},
                {"kind": "table", "columns": [{"name": "qty"}]},
            ]
        }
        other = {
            "elements": [
                {"kind": "text_block", "text": "A"},
                {"kind": "table", "columns": [{"name": "qty"}]},
                {"kind": "checkbox", "text": "x"},
            ]
        }
        self.assertNotEqual(layout_signature(artifact), layout_signature(other))
        self.assertIn(LAYOUT_SIGNATURE_VERSION, "1")

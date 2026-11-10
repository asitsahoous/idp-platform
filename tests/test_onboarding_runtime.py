from __future__ import annotations

import unittest

from idp_platform.contracts.packet import StageDisposition
from idp_platform.learning.overlays import REGISTRY, overlay_markers_for, tenant_scope
from idp_platform.onboarding.pack_builder import build_draft_pack
from idp_platform.runtime.intake_router import _classify_parse_artifact
from idp_platform.runtime.packet_stages import classify, extraction_registered


class PackBuilderTests(unittest.TestCase):
    def test_confirmed_fields_become_a_declarative_contract(self):
        pack = build_draft_pack(
            type_id="curriculum_vitae",
            display_name="Resume",
            sector_id="general",
            version="v1",
            fields=[
                {"field_id": "candidate_name", "label": "Name", "definition": "Full name", "value_type": "string"},
                {"field_id": "email", "label": "Email", "definition": "Email address", "value_type": "string"},
            ],
        )
        self.assertEqual([field["name"] for field in pack["schema"]["fields"]], ["candidate_name", "email"])
        self.assertEqual(len(pack["element_contract"]["fields"]), 2)
        self.assertIn("Name", pack["element_contract"]["fields"][0]["regex"])
        self.assertEqual(pack["element_contract"]["fields"][0]["source_element_id"], "tenant-unbound")


class TenantRoutingTests(unittest.TestCase):
    def tearDown(self) -> None:
        REGISTRY.reset("t-onboard")

    def test_activated_markers_classify_and_route_to_tenant_extract(self):
        tenant = "t-onboard"
        markers = (r"\bcurriculum\s+vitae\b", r"\bwork\s+experience\b")
        REGISTRY.activate_type_markers(tenant, "curriculum_vitae", markers)
        REGISTRY.mark_extractable(tenant, "curriculum_vitae", True)
        text = "curriculum vitae\nwork experience: engineer"
        extra = overlay_markers_for(tenant)
        result = classify(text, tuple(sorted(set(extra) | {"commercial_invoice"})), extra_markers=extra)
        self.assertEqual((result.disposition, result.document_type_id), (StageDisposition.KNOWN, "curriculum_vitae"))
        self.assertTrue(extraction_registered("curriculum_vitae", tenant_id=tenant))
        artifact = {
            "artifact_id": "r1",
            "source_sha256": "1" * 64,
            "pages": [{"page_number": 1}],
            "elements": [{"element_id": "e1", "page": 1, "kind": "text_block", "text": text}],
        }
        with tenant_scope(tenant):
            route = _classify_parse_artifact(artifact, tenant_id=tenant)
        self.assertEqual(route.document_type_id, "curriculum_vitae")
        self.assertEqual(route.execution_plan, "single_extraction")
        self.assertEqual(route.sector_id, "general")


if __name__ == "__main__":
    unittest.main()

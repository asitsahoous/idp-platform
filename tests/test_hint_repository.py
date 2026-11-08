from __future__ import annotations

import os
import unittest
from uuid import uuid4

from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.hint_repository import (
    EMPTY_HINT_CATALOG_SHA256,
    HINT_KIND,
    HintCatalog,
    HintRepository,
)
from idp_platform.storage.improvement_ledger import ImprovementLedger


class HintRepositoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        url = os.environ.get("IDP_ACCEPTANCE_DATABASE_URL")
        if not url:
            raise unittest.SkipTest("IDP_ACCEPTANCE_DATABASE_URL required")
        apply_migrations(url)
        cls.pool = create_pool(url)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.pool.close()

    def test_empty_catalog_digest_is_stable_and_field_match_is_exact(self) -> None:
        repo = HintRepository(self.pool)
        tenant = f"hint-repo-{uuid4().hex[:8]}"
        empty = repo.freeze_catalog(tenant, "bill_of_lading", "a" * 64)
        self.assertEqual(empty.digest, EMPTY_HINT_CATALOG_SHA256)
        catalog = HintCatalog(
            digest="x",
            entries=[
                {
                    "field_id": "consignee_name",
                    "layout_signature": "b" * 64,
                    "type_digest": "a" * 64,
                    "hint_kind": HINT_KIND,
                }
            ],
            hint_set_ids=[],
        )
        self.assertEqual(
            repo.hinted_field_ids(catalog, layout_signature="b" * 64, type_digest="a" * 64),
            frozenset({"consignee_name"}),
        )
        self.assertEqual(
            repo.hinted_field_ids(catalog, layout_signature="c" * 64, type_digest="a" * 64),
            frozenset(),
        )

    def test_type_digest_skew_retires_via_ledger(self) -> None:
        ledger = ImprovementLedger(self.pool)
        repo = HintRepository(self.pool, ledger=ledger)
        tenant = f"hint-skew-{uuid4().hex[:8]}"
        hint_set_id = uuid4()
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO hint_sets(hint_set_id,tenant_id,document_type_id,type_digest,field_id,element_type,
                       layout_signature,source_family,hint_kind,support_count,correction_rate,source_decision_ids,
                       hint_sha256,generated_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s)""",
                (
                    hint_set_id, tenant, "bill_of_lading", "a" * 64, "consignee_name", "NamedParty",
                    "b" * 64, "application/json", "ESCALATE", 2, 1.0, '["d1","d2"]', "c" * 64, "test",
                ),
            )
        actions = repo.evaluate_tripwires(
            tenant, current_type_digests={"bill_of_lading": "d" * 64}, retired_by="tester"
        )
        self.assertEqual(actions[0]["reason_code"], "TYPE_DIGEST_SKEW")
        frozen = repo.freeze_catalog(tenant, "bill_of_lading", "a" * 64)
        self.assertEqual(frozen.entries, [])
        kinds = {row["entry_kind"] for row in ledger.list_entries(tenant)}
        self.assertIn("HINT_SET_RETIRED", kinds)

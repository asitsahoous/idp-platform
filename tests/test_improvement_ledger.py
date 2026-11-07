from __future__ import annotations

import unittest

from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.improvement_ledger import ImprovementLedger


class ImprovementLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import os

        url = os.environ.get("IDP_ACCEPTANCE_DATABASE_URL")
        if not url:
            raise unittest.SkipTest("IDP_ACCEPTANCE_DATABASE_URL required")
        apply_migrations(url)
        cls.pool = create_pool(url)
        cls.ledger = ImprovementLedger(cls.pool)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.pool.close()

    def test_entries_are_append_only_records(self) -> None:
        from uuid import uuid4

        entry_id = self.ledger.record(
            "tenant-a",
            entry_kind="LEARNING_CANDIDATE_DRAFTED",
            aggregate_type="learning_candidate",
            aggregate_id=uuid4(),
            summary={"candidate_kind": "DOCUMENT_TYPE", "document_type_id": "proposed_type"},
        )
        rows = self.ledger.list_entries("tenant-a", limit=5)
        self.assertTrue(any(row["entry_id"] == entry_id for row in rows))

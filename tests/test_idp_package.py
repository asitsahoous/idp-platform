from __future__ import annotations

import unittest

from idp_platform.packages.idp_package import list_idp_packages, resolve_idp_package


class IdpPackageTests(unittest.TestCase):
    def test_trade_finance_package_loads(self) -> None:
        packages = list_idp_packages()
        self.assertTrue(any(p["package_id"] == "trade_finance_idp" for p in packages))
        pkg, digest = resolve_idp_package("trade_finance", "trade_finance_idp", "1")
        self.assertEqual(pkg["sector_id"], "trade_finance")
        self.assertEqual(pkg["modeled_document_type_count"], 6)
        self.assertTrue(digest)
        self.assertIn("letter_of_credit", [p["packet_type_id"] for p in pkg["packet_types"]])


if __name__ == "__main__":
    unittest.main()

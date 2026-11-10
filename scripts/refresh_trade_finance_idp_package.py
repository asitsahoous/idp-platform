#!/usr/bin/env python3
"""Regenerate domains/trade_finance/trade_finance_idp/v1/package.json from live taxonomy."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from idp_platform.domains.document_types import all_document_types  # noqa: E402
from idp_platform.domains.registry import _BINDINGS, resolve_packet_manifest  # noqa: E402
from idp_platform.rules.registry import resolve_rule_catalog  # noqa: E402


def main() -> None:
    tf = [p for p in all_document_types() if p.sector_id == "trade_finance"]
    modeled = {k[1] for k in _BINDINGS if k[0] == "trade_finance" and k[1] != "unclassified"}
    by_family = defaultdict(list)
    for p in sorted(tf, key=lambda x: x.type_id):
        by_family[p.family].append({
            "type_id": p.type_id,
            "display_name": p.display_name,
            "status": p.status,
            "extraction": p.type_id in modeled,
            "aliases": list(p.aliases),
        })
    lc_manifest, lc_digest = resolve_packet_manifest("trade_finance", "letter_of_credit", "v1")
    inv_manifest, inv_digest = resolve_packet_manifest("trade_finance", "invoice_processing", "v1")
    catalog, catalog_digest = resolve_rule_catalog("trade_finance", "ucp_isbp_lc_v1", "1")
    pkg = {
        "package_id": "trade_finance_idp",
        "sector_id": "trade_finance",
        "version": "1",
        "display_name": "Trade Finance IDP Package",
        "summary": "Vertical bundle: taxonomy, extraction packs, LC and invoice packets, UCP/ISBP rule catalog.",
        "document_type_count": len(tf),
        "modeled_document_type_count": len([p for p in tf if p.status == "modeled"]),
        "document_types_by_family": dict(sorted(by_family.items())),
        "check_standards": catalog["standards"],
        "check_types": [
            {"check_type_id": "UCP600_CROSS_DOCUMENT", "title": "UCP 600 cross-document consistency", "corpus_id": "UCP600"},
            {"check_type_id": "UCP600_LC_AMOUNT", "title": "UCP 600 amount and tolerance vs documentary credit", "corpus_id": "UCP600"},
            {"check_type_id": "ISBP821_SET_ALIGNMENT", "title": "ISBP banking practice alignment in document set", "corpus_id": "ISBP821"},
            {"check_type_id": "INSURANCE_CIF_COVERAGE", "title": "Insurance coverage vs invoice (CIF-style)", "corpus_id": "UCP600"},
        ],
        "rulebooks": [{"rulebook_id": "ucp_isbp_lc_v1", "digest": catalog_digest, "executable_rules": [r["rule_id"] for r in catalog["rules"] if r.get("executable", True) is not False]}],
        "packet_types": [
            {"packet_type_id": "letter_of_credit", "version": "v1", "manifest_digest": lc_digest, "rulebook_id": lc_manifest.get("rulebook_id"), "required_document_types": lc_manifest["required_document_types"], "comparison_rule_count": len(lc_manifest["comparison_rules"])},
            {"packet_type_id": "invoice_processing", "version": "v1", "manifest_digest": inv_digest, "rulebook_id": inv_manifest.get("rulebook_id"), "required_document_types": inv_manifest["required_document_types"], "comparison_rule_count": len(inv_manifest["comparison_rules"])},
        ],
        "workbook_alignment": {
            "source": "TF Sample Creation Planning / priority doc lists",
            "classify_coverage": "69 taxonomy profiles",
            "extract_tier1_modeled": sorted(modeled),
            "guarantee_types_classify_only": [p.type_id for p in tf if p.family == "guarantee"],
        },
    }
    out = ROOT / "src/idp_platform/domains/trade_finance/trade_finance_idp/v1/package.json"
    out.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
    print("Wrote", out)


if __name__ == "__main__":
    main()

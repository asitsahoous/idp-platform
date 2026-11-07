#!/usr/bin/env python3
"""Scaffold a new document-type domain pack from an onboarding proposal.

This is the second half of the new-document-type learning pathway. When a document cannot be
classified to a known type, `runtime.packet_stages.propose_document_type` emits a reviewable
proposal (observed element kinds + salient vocabulary). After a human approves it, this tool
writes a domain-pack *skeleton* so the harness, type-by-element cells, and element skills have
a learnable starting point grounded in the document's actual element types.

What it does NOT do (deliberately, so nothing is auto-trusted):
- It does not register an executable binding (that is a reviewed code change in
  `domains.registry._BINDINGS` with a harness), so a scaffolded type stays classify/review-only.
- It does not move any pin or let anything be extracted.

Usage:
    # From a saved proposal (the dict returned by propose_document_type):
    uv run python scripts/scaffold_document_type.py --type-id inspection_certificate \
        --display-name "Inspection Certificate" --from-proposal .data/proposal.json \
        --out onboarding

    # Or specify element kinds directly:
    uv run python scripts/scaffold_document_type.py --type-id inspection_certificate \
        --display-name "Inspection Certificate" --elements Text,Table,Presence --out onboarding
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

_ELEMENT_DIRECTORIES = {
    "Table": "table", "KeyValue": "key_value", "CheckboxMarks": "checkbox_marks",
    "FreeText": "free_text", "Presence": "presence", "Handwriting": "handwriting",
    "Text": "text", "Derived": "derived",
}
_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")


def _cell_stub(type_id: str, version: str, element_kind: str, salient: list[str]) -> dict:
    return {
        "cell_version": "scaffold-v1",
        "document_type_id": type_id,
        "type_version": version,
        "element_kind": element_kind,
        "applicability": {"status": "draft", "note": "Scaffolded for onboarding; confirm before use."},
        "guidance": [
            f"Describe how a {element_kind} element behaves for {type_id}. "
            f"Observed salient terms: {', '.join(salient) or 'n/a'}."
        ],
        "approved_evidence_refs": [],
        "executor_config": {},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--type-id", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--sector", default="trade_finance")
    parser.add_argument("--version", default="v1")
    parser.add_argument("--elements", default="", help="comma-separated ElementKinds, e.g. Text,Table,Presence")
    parser.add_argument("--from-proposal", type=Path, help="JSON proposal from propose_document_type")
    parser.add_argument("--out", type=Path, default=Path("onboarding"),
                        help="staging root; promote into src/idp_platform/domains after review")
    args = parser.parse_args()

    for value in (args.type_id, args.sector, args.version):
        if not _IDENTIFIER.fullmatch(value):
            raise SystemExit(f"Invalid identifier: {value!r} (lowercase letters, digits, _ and - only)")

    salient: list[str] = []
    elements: list[str] = [e.strip() for e in args.elements.split(",") if e.strip()]
    if args.from_proposal:
        proposal = json.loads(args.from_proposal.read_text(encoding="utf-8"))
        elements = elements or list(proposal.get("observed_element_kinds", []))
        salient = list(proposal.get("salient_terms", []))
    elements = elements or ["Text"]
    unknown = [e for e in elements if e not in _ELEMENT_DIRECTORIES]
    if unknown:
        raise SystemExit(f"Unknown element kinds: {unknown}. Allowed: {sorted(_ELEMENT_DIRECTORIES)}")

    pack = args.out / args.sector / args.type_id / args.version
    (pack / "cells").mkdir(parents=True, exist_ok=True)

    def write(rel: str, data) -> None:
        text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1) + "\n"
        (pack / rel).write_text(text, encoding="utf-8")

    write("schema.json", {"type_id": args.type_id, "version": args.version, "fields": []})
    write("element_contract.json", {"contract_version": "1", "fields": []})
    write("retry_policy.json", {"policy_version": "1", "default_max_attempts": 1, "field_max_attempts": {}})
    write("routing_profile.json", {
        "profile_version": "1", "baseline_tier": 0, "max_document_budget_units": 0, "field_consequence_class": {},
    })
    for kind in elements:
        write(f"cells/{_ELEMENT_DIRECTORIES[kind]}.json", _cell_stub(args.type_id, args.version, kind, salient))
    write("SKILL.md",
          f"# {args.display_name} {args.version}\n\n"
          f"Scaffolded onboarding skeleton for `{args.type_id}` (sector `{args.sector}`).\n\n"
          f"Observed element kinds: {', '.join(elements)}.\n"
          f"Salient terms: {', '.join(salient) or 'n/a'}.\n\n"
          "Define the extractable fields and their evidence rules here, then populate `schema.json`\n"
          "and `element_contract.json`, author each cell in `cells/`, and add fixtures before\n"
          "registering an executable binding in `domains.registry._BINDINGS`.\n")
    write("README.md",
          f"# {args.display_name}\n\nStatus: SCAFFOLDED (classify/review-only until a binding is added).\n")
    write("CANDIDATE.json", {
        "type_id": args.type_id, "display_name": args.display_name, "sector_id": args.sector,
        "version": args.version, "observed_element_kinds": elements, "salient_terms": salient,
        "status": "scaffolded", "next_steps": [
            "Add a classifier marker entry in domains/document_types.py (status='recognized').",
            "Author schema.json fields, element_contract.json, and cells/*.json.",
            "Add fixtures and an executable binding in domains/registry._BINDINGS (status -> 'modeled').",
        ],
    })

    print(json.dumps({"scaffolded": str(pack), "elements": elements,
                      "promote_to": f"src/idp_platform/domains/{args.sector}/{args.type_id}/{args.version}"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

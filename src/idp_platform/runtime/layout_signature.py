"""Deterministic, versioned layout signature over a canonical parse artifact."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

LAYOUT_SIGNATURE_VERSION = "1"


def layout_signature(parse_artifact: Mapping[str, Any]) -> str:
    """Hash structural tokens only. Values, ids, and bboxes must not participate.

    Two documents of the same template therefore share a signature even when
    field text differs. Reordering elements in the parse list does not change
    the digest; adding or removing an element kind or table column does.
    """
    kinds: list[str] = []
    columns: list[str] = []
    for element in parse_artifact.get("elements") or []:
        if not isinstance(element, dict):
            continue
        kind = element.get("kind")
        if isinstance(kind, str) and kind.strip():
            kinds.append(kind.strip())
        raw_columns = element.get("columns")
        if isinstance(raw_columns, list):
            for column in raw_columns:
                if isinstance(column, str) and column.strip():
                    columns.append(column.strip())
                elif isinstance(column, dict):
                    name = column.get("name") or column.get("header") or column.get("text")
                    if isinstance(name, str) and name.strip():
                        columns.append(name.strip())
    payload = {
        "version": LAYOUT_SIGNATURE_VERSION,
        "kinds": sorted(kinds),
        "columns": sorted(columns),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

"""Slice a canonical parse artifact to a page-bounded segment."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def slice_parse_artifact(parse_artifact: dict[str, Any], pages: tuple[int, ...]) -> dict[str, Any]:
    if not pages:
        raise ValueError("Segment pages must be non-empty")
    page_set = set(pages)
    source_pages = parse_artifact.get("pages", [])
    if not isinstance(source_pages, list):
        raise ValueError("Parse artifact pages must be a list")
    segment_pages = [page for page in source_pages if isinstance(page, dict) and page.get("page_number") in page_set]
    if len(segment_pages) != len(page_set):
        raise ValueError("Segment pages are not all present in the parse artifact")
    segment_pages.sort(key=lambda item: item["page_number"])
    elements = [
        element
        for element in parse_artifact.get("elements", [])
        if isinstance(element, dict) and element.get("page") in page_set
    ]
    suffix = hashlib.sha256(json.dumps(sorted(pages)).encode()).hexdigest()[:12]
    base_id = str(parse_artifact.get("artifact_id") or "parse")
    source_id = str(parse_artifact.get("source_artifact_id") or base_id)
    source_sha = parse_artifact.get("source_sha256")
    if not isinstance(source_sha, str) or len(source_sha) != 64:
        raise ValueError("Parse artifact requires source_sha256")
    return {
        "artifact_id": f"{base_id}-seg-{suffix}",
        "source_artifact_id": source_id,
        "source_sha256": source_sha,
        "parent_source_sha256": source_sha,
        "segment_pages": list(pages),
        "pages": segment_pages,
        "elements": elements,
    }

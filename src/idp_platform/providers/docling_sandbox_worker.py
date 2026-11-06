"""Minimal isolated Docling child process; never imported by the API worker."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from docling.document_converter import DocumentConverter


def main() -> int:
    source, output, max_pages, artifact_id, source_sha256 = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
    result = DocumentConverter().convert(source)
    pages = list(result.document.pages)
    if not pages or len(pages) > max_pages:
        return 2
    text = result.document.export_to_markdown()
    document = {"artifact_id": f"parse-docling-{hashlib.sha256(source.read_bytes()).hexdigest()[:16]}", "source_artifact_id": artifact_id,
                "source_sha256": source_sha256,
                "pages": [{"page_number": index + 1, "width": 1000, "height": 1400, "coordinate_system": "image_pixels", "rotation": 0} for index in range(len(pages))],
                "elements": [{"element_id": "docling-text-1", "page": 1, "bbox": [1, 1, 999, 1399], "kind": "text_block", "text": text}]}
    output.write_text(json.dumps(document))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

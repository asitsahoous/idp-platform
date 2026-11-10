"""Minimal isolated Docling child process; never imported by the API worker."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

from docling.document_converter import DocumentConverter

_TOTAL_HINTS = ("TOTAL", "SUBTOTAL", "SUM")


def _page_dimensions(page_obj: Any) -> tuple[int, int]:
    size = getattr(page_obj, "size", None)
    raw_w = getattr(size, "width", None)
    raw_h = getattr(size, "height", None)
    width = int(round(float(raw_w))) if isinstance(raw_w, (int, float)) and raw_w > 0 else 1000
    height = int(round(float(raw_h))) if isinstance(raw_h, (int, float)) and raw_h > 0 else 1400
    return max(width, 100), max(height, 100)


def _clamp_bbox(raw_bbox: Any, page_width: int, page_height: int) -> list[int]:
    if raw_bbox is None:
        return [1, 1, page_width - 1, page_height - 1]
    left = getattr(raw_bbox, "l", None)
    top = getattr(raw_bbox, "t", None)
    right = getattr(raw_bbox, "r", None)
    bottom = getattr(raw_bbox, "b", None)
    origin = str(getattr(raw_bbox, "coord_origin", "")).upper()
    if not all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in (left, top, right, bottom)):
        return [1, 1, page_width - 1, page_height - 1]
    l_val, r_val = float(min(left, right)), float(max(left, right))
    if "BOTTOMLEFT" in origin:
        y_top = float(page_height) - float(max(top, bottom))
        y_bottom = float(page_height) - float(min(top, bottom))
    else:
        y_top = float(min(top, bottom))
        y_bottom = float(max(top, bottom))
    x0 = max(0, min(page_width - 2, int(math.floor(l_val))))
    y0 = max(0, min(page_height - 2, int(math.floor(y_top))))
    x1 = max(x0 + 1, min(page_width, int(math.ceil(r_val))))
    y1 = max(y0 + 1, min(page_height, int(math.ceil(y_bottom))))
    return [x0, y0, x1, y1]


def _split_line_segments(text: str) -> list[str]:
    """Break combined two-column lines into individual labeled segments."""
    lines: list[str] = []
    for raw_line in text.splitlines():
        cleaned = raw_line.strip()
        if not cleaned:
            continue
        parts = re.split(
            r"\s+(?=(?:Invoice\s+No|Inv\s+Ref|Advice\s+No|Invoice\s+Total|Grand\s+Sum|Net\s+Due|Total|Date|Incoterms|Seller|Vendor|Payee|Buyer|Beneficiary|Exporter|Exporting\s+(?:Beneficiary|Shipper)|Consignor(?:\s+Entity)?|Order\s+Party|Consigned\s+Order|Form\s+Status|Document\s+Copy|Insurer|Underwriter|Insured(?:\s+value(?:\s*\([A-Z]{3}\))?)?|Assured\s+Party|Policy\s+(?:holder|number|/)|Bordereau\s+Ref|Effective\s+date|Expiry\s+date|Sum\s+Insured|Covered\s+Valuation|Coverage\s+(?:Basis|Status)|Basis\s+Pct|Port\s+of\s+(?:Loading|Discharge)|Load\s+(?:Harbour|PortCode)|Discharge\s+(?:Harbour|PortCode)|Currency|B/L\s+No|Waybill\s+Ref|Manifest\s+Ref|Booking\s+(?:No|ID)|Book\s+Ref|Shipper|Consignee|Notify\s+(?:Party|Contact)|Arrival\s+Notify|Vessel|Ship\s+Name|Voyage(?:\s+(?:Code|Ref))?|Packing\s+List\s+No|Pack\s+Ref|Gross\s+[Ww]eight|Cargo\s+Weight|Total\s+cartons|Units\s+Count|Shipment\s+ref|COO\s+Ref|Origin\s+Cert\s+Ref|Certificate\s+(?:No|Number)|Country\s+of\s+[Oo]rigin|Manufactured\s+Country|HS\s+Code|WR\s+No|Depositor|Bonded\s+Location)\s*:)",
            cleaned,
            flags=re.IGNORECASE,
        )
        if len(parts) > 1:
            for part in parts:
                part_clean = part.strip()
                if part_clean and part_clean not in lines:
                    lines.append(part_clean)
        else:
            lines.append(cleaned)
    return lines


def _extract_table_rows(
    item: Any,
    page_no: int,
    table_index: int,
    page_width: int,
    page_height: int,
    table_bbox: list[int],
) -> tuple[list[dict[str, Any]], list[str]]:
    data = getattr(item, "data", None)
    grid = getattr(data, "grid", None)
    if not isinstance(grid, list) or not grid:
        return [], []
    rows_out: list[dict[str, Any]] = []
    md_lines: list[str] = []
    num_rows = max(len(grid), 1)
    tx0, ty0, tx1, ty1 = table_bbox
    row_h = max(1, (ty1 - ty0) // num_rows)
    for r_idx, row in enumerate(grid):
        if not isinstance(row, list) or not row:
            continue
        num_cols = max(len(row), 1)
        col_w = max(1, (tx1 - tx0) // num_cols)
        ry0 = min(page_height - 2, ty0 + r_idx * row_h)
        ry1 = max(ry0 + 1, min(page_height, ry0 + row_h))
        row_texts = [str(getattr(c, "text", "") or "").strip() for c in row]
        if not any(row_texts):
            continue
        is_header = r_idx == 0 and any(bool(getattr(c, "column_header", False)) for c in row)
        upper_joined = " ".join(row_texts).upper()
        is_total = (not is_header) and any(
            cell_txt.upper().startswith(_TOTAL_HINTS) or cell_txt.upper() in _TOTAL_HINTS
            for cell_txt in row_texts
            if cell_txt
        )
        row_type = "header" if is_header else ("total" if is_total else None)
        cells_out: list[dict[str, Any]] = []
        for c_idx, cell in enumerate(row):
            cell_text = str(getattr(cell, "text", "") or "").strip()
            cell_bbox_raw = getattr(cell, "bbox", None)
            if cell_bbox_raw is not None:
                cbbox = _clamp_bbox(cell_bbox_raw, page_width, page_height)
            else:
                cx0 = min(page_width - 2, tx0 + c_idx * col_w)
                cx1 = max(cx0 + 1, min(page_width, cx0 + col_w))
                cbbox = [cx0, ry0, cx1, ry1]
            cell_entry: dict[str, Any] = {
                "cell_id": f"docling-p{page_no}-tbl{table_index}-r{r_idx + 1}c{c_idx + 1}",
                "bbox": cbbox,
                "text": cell_text,
            }
            if row_type is not None:
                cell_entry["row_type"] = row_type
            cells_out.append(cell_entry)
        if cells_out:
            rows_out.append({"cells": cells_out})
            md_lines.append(" | ".join(row_texts))
            if is_header and not is_total and upper_joined:
                md_lines.append(" | ".join("---" for _ in row_texts))
    return rows_out, md_lines


def main() -> int:
    source, output, max_pages, artifact_id, source_sha256 = (
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        sys.argv[4],
        sys.argv[5],
    )
    result = DocumentConverter().convert(source)
    doc = result.document
    raw_pages = doc.pages if isinstance(getattr(doc, "pages", None), dict) else {}
    page_count = len(raw_pages) if raw_pages else len(list(getattr(doc, "pages", [])))
    if page_count <= 0 or page_count > max_pages:
        return 2

    pages_out: list[dict[str, Any]] = []
    page_dims: dict[int, tuple[int, int]] = {}
    for index in range(page_count):
        page_no = index + 1
        page_obj = raw_pages.get(page_no) if isinstance(raw_pages, dict) else None
        width, height = _page_dimensions(page_obj)
        page_dims[page_no] = (width, height)
        pages_out.append(
            {
                "page_number": page_no,
                "width": width,
                "height": height,
                "coordinate_system": "image_pixels",
                "rotation": 0,
            }
        )

    elements: list[dict[str, Any]] = []
    reading_order = 0
    per_page_counts: dict[int, int] = {p: 0 for p in range(1, page_count + 1)}
    per_page_tables: dict[int, int] = {p: 0 for p in range(1, page_count + 1)}

    for item, _level in doc.iterate_items():
        prov_list = getattr(item, "prov", None) or []
        prov0 = prov_list[0] if prov_list else None
        page_no = getattr(prov0, "page_no", 1)
        if not isinstance(page_no, int) or page_no not in page_dims:
            page_no = 1
        width, height = page_dims[page_no]
        bbox = _clamp_bbox(getattr(prov0, "bbox", None), width, height)
        cls_name = type(item).__name__

        if cls_name == "TableItem" or hasattr(item, "data") and hasattr(getattr(item, "data", None), "grid"):
            per_page_tables[page_no] += 1
            tbl_idx = per_page_tables[page_no]
            rows_out, md_lines = _extract_table_rows(item, page_no, tbl_idx, width, height, bbox)
            if rows_out:
                reading_order += 1
                table_el: dict[str, Any] = {
                    "element_id": f"docling-p{page_no}-tbl{tbl_idx}",
                    "page": page_no,
                    "bbox": bbox,
                    "reading_order": reading_order,
                    "kind": "table",
                    "rows": rows_out,
                }
                if md_lines:
                    table_el["text"] = "\n".join(md_lines)
                elements.append(table_el)
                per_page_counts[page_no] += 1
                continue

        raw_text = getattr(item, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            continue
        for segment in _split_line_segments(raw_text):
            reading_order += 1
            per_page_counts[page_no] += 1
            seq = per_page_counts[page_no]
            elements.append(
                {
                    "element_id": f"docling-p{page_no}-t{seq}",
                    "page": page_no,
                    "bbox": bbox,
                    "reading_order": reading_order,
                    "kind": "text_block",
                    "text": segment,
                }
            )

    for page_no in range(1, page_count + 1):
        try:
            page_md = doc.export_to_markdown(page_no=page_no).strip()
        except Exception:
            page_md = ""
        if not page_md and page_count == 1:
            page_md = doc.export_to_markdown().strip()
        if page_md:
            width, height = page_dims[page_no]
            reading_order += 1
            elements.append(
                {
                    "element_id": (
                        "docling-text-1"
                        if page_no == 1 and not any(e["element_id"] == "docling-text-1" for e in elements)
                        else f"docling-p{page_no}-summary"
                    ),
                    "page": page_no,
                    "bbox": [1, 1, width - 1, height - 1],
                    "reading_order": reading_order,
                    "kind": "text_block",
                    "text": page_md,
                }
            )

    if not elements:
        width, height = page_dims[1]
        elements.append(
            {
                "element_id": "docling-text-1",
                "page": 1,
                "bbox": [1, 1, width - 1, height - 1],
                "reading_order": 1,
                "kind": "text_block",
                "text": doc.export_to_markdown(),
            }
        )

    document = {
        "artifact_id": f"parse-docling-{hashlib.sha256(source.read_bytes()).hexdigest()[:16]}",
        "source_artifact_id": artifact_id,
        "source_sha256": source_sha256,
        "pages": pages_out,
        "elements": elements,
    }
    output.write_text(json.dumps(document))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


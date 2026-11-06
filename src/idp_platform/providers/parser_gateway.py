"""Parser boundary for normalized page/element artifacts."""

from __future__ import annotations

import json
import math
import re
from typing import Any, Protocol

from idp_platform.contracts.base import ArtifactRef


class ParserGateway(Protocol):
    """Convert immutable source bytes into the platform's canonical parse shape."""

    def parse(self, source: ArtifactRef, content: bytes) -> dict[str, Any]: ...


def _object_without_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant: {value}")


def _identifier(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _positive_integer(value: Any) -> bool:
    return type(value) is int and value > 0


def _number(value: Any) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _bbox(value: Any, page: dict[str, Any]) -> bool:
    return (
        isinstance(value, list)
        and len(value) == 4
        and all(_number(coordinate) for coordinate in value)
        and 0 <= value[0] < value[2] <= page["width"]
        and 0 <= value[1] < value[3] <= page["height"]
    )


def _validate_document(document: Any) -> None:
    if not isinstance(document, dict):
        raise ValueError("Parse artifact must be an object")
    for field in ("artifact_id", "source_artifact_id"):
        if not _identifier(document.get(field)):
            raise ValueError(f"Parse artifact requires a non-empty {field}")
    digest = document.get("source_sha256")
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-fA-F]{64}", digest) is None:
        raise ValueError("Parse artifact source_sha256 must be 64 hexadecimal characters")

    pages = document.get("pages")
    elements = document.get("elements")
    if not isinstance(pages, list) or not pages or not isinstance(elements, list):
        raise ValueError("Parse artifact requires a non-empty pages[] and an elements[]")
    pages_by_number: dict[int, dict[str, Any]] = {}
    for page in pages:
        if not isinstance(page, dict) or not _positive_integer(page.get("page_number")):
            raise ValueError("Each page requires a positive integer page_number")
        number = page["page_number"]
        if number in pages_by_number:
            raise ValueError(f"Duplicate page_number: {number}")
        if not all(_number(page.get(field)) and page[field] > 0 for field in ("width", "height")):
            raise ValueError(f"Page {number} requires finite positive dimensions")
        if page.get("coordinate_system") != "image_pixels":
            raise ValueError(f"Page {number} has an unsupported coordinate_system")
        if type(page.get("rotation")) is not int or page["rotation"] not in (0, 90, 180, 270):
            raise ValueError(f"Page {number} requires a rotation of 0, 90, 180, or 270")
        pages_by_number[number] = page

    element_ids: set[str] = set()
    cell_ids: set[str] = set()
    handwriting_line_ids: set[str] = set()
    for element in elements:
        if not isinstance(element, dict) or not _identifier(element.get("element_id")):
            raise ValueError("Each element requires a non-empty element_id")
        element_id = element["element_id"]
        if element_id in element_ids:
            raise ValueError(f"Duplicate element_id: {element_id}")
        element_ids.add(element_id)
        page_number = element.get("page")
        if not _positive_integer(page_number) or page_number not in pages_by_number:
            raise ValueError(f"Element {element_id} references an unknown page")
        page = pages_by_number[page_number]
        if not _bbox(element.get("bbox"), page):
            raise ValueError(f"Element {element_id} has an invalid bounding box")
        if "reading_order" in element and not _positive_integer(element["reading_order"]):
            raise ValueError(f"Element {element_id} has an invalid reading_order")
        kind = element.get("kind")
        if kind in ("text_block", "signature_region", "stamp_region"):
            if not isinstance(element.get("text"), str) or "rows" in element:
                raise ValueError(f"Element {element_id} requires text and no table rows")
        elif kind == "mark_region":
            if "rows" in element or element.get("mark_state") not in {
                "checked", "unchecked", "ambiguous", "obscured"
            }:
                raise ValueError(f"Mark region {element_id} has an invalid state")
            confidence = element.get("confidence")
            if confidence is not None and (not _number(confidence) or not 0 <= confidence <= 1):
                raise ValueError(f"Mark region {element_id} has invalid confidence")
        elif kind == "handwriting_region":
            if "text" in element or "rows" in element:
                raise ValueError(f"Handwriting region {element_id} must not contain text or table rows")
            lines = element.get("lines")
            if not isinstance(lines, list) or not lines:
                raise ValueError(f"Handwriting region {element_id} requires non-empty lines[]")
            reading_orders: set[int] = set()
            for line in lines:
                if not isinstance(line, dict) or set(line) != {
                    "line_id", "reading_order", "bbox", "text", "confidence"
                }:
                    raise ValueError(f"Handwriting region {element_id} has an invalid line shape")
                line_id = line["line_id"]
                if not _identifier(line_id) or line_id in handwriting_line_ids:
                    raise ValueError(f"Handwriting region {element_id} has a duplicate or invalid line_id")
                handwriting_line_ids.add(line_id)
                order = line["reading_order"]
                if not _positive_integer(order) or order in reading_orders:
                    raise ValueError(f"Handwriting region {element_id} has an invalid reading_order")
                reading_orders.add(order)
                if (not _bbox(line["bbox"], page) or not isinstance(line["text"], str)
                        or not _number(line["confidence"]) or not 0 <= line["confidence"] <= 1):
                    raise ValueError(f"Handwriting region {element_id} has an invalid line value")
        elif kind == "table":
            if "text" in element and not isinstance(element["text"], str):
                raise ValueError(f"Table {element_id} has invalid text")
            rows = element.get("rows")
            if not isinstance(rows, list) or not rows:
                raise ValueError(f"Table {element_id} requires non-empty rows[]")
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("cells"), list) or not row["cells"]:
                    raise ValueError(f"Table {element_id} requires non-empty cells[] in each row")
                for cell in row["cells"]:
                    if not isinstance(cell, dict) or not _identifier(cell.get("cell_id")):
                        raise ValueError(f"Table {element_id} requires a cell_id for each cell")
                    cell_id = cell["cell_id"]
                    if cell_id in cell_ids:
                        raise ValueError(f"Duplicate cell_id: {cell_id}")
                    cell_ids.add(cell_id)
                    if not isinstance(cell.get("text"), str) or not _bbox(cell.get("bbox"), page):
                        raise ValueError(f"Cell {cell_id} requires text and a valid bounding box")
                    if "row_type" in cell and not _identifier(cell["row_type"]):
                        raise ValueError(f"Cell {cell_id} has an invalid row_type")
        else:
            raise ValueError(f"Element {element_id} has an unsupported kind")


class SavedParseArtifactParser:
    """Accept a saved canonical parse JSON only after structural validation."""

    def parse(self, source: ArtifactRef, content: bytes) -> dict[str, Any]:
        if source.media_type not in {"application/json", "application/vnd.idp.parse+json"}:
            raise ValueError("M1 accepts saved parse-artifact JSON; no PDF or image parser is configured")
        try:
            document = json.loads(
                content, object_pairs_hook=_object_without_duplicate_keys, parse_constant=_reject_constant
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("M1 input is not valid canonical parse-artifact JSON") from exc
        _validate_document(document)
        return document

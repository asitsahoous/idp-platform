"""Deterministic, evidence-preserving mechanics for reusable element kinds.

These functions deliberately know nothing about a document type.  Type-by-
element cells provide column meaning and derivation inputs; type harnesses own
business validation and exception policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Literal


class ElementExecutionError(ValueError):
    """A canonical element cannot satisfy its declared, deterministic contract."""


@dataclass(frozen=True, slots=True)
class TableColumn:
    """One semantic column supplied by a type-by-table cell."""

    field: str
    index: int
    value_type: Literal["text", "integer", "decimal"]


@dataclass(frozen=True, slots=True)
class TableExecution:
    """Generic table mechanics with evidence kept separate by row role."""

    rows: tuple[dict[str, Any], ...]
    data_evidence: tuple[dict[str, Any], ...]
    total_evidence: tuple[dict[str, Any], ...]
    evidence_by_column: dict[str, tuple[dict[str, Any], ...]]
    total_evidence_by_column: dict[str, tuple[dict[str, Any], ...]]


@dataclass(frozen=True, slots=True)
class DerivedExecution:
    """A reproducible arithmetic result and the source evidence used."""

    value: str
    evidence: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class MarkExecution:
    """One classified mark, retaining ambiguity instead of forcing a value."""

    element_id: str
    state: Literal["checked", "unchecked", "ambiguous", "obscured"]
    confidence: float | None
    evidence: dict[str, Any]


@dataclass(frozen=True, slots=True)
class PresenceExecution:
    """Presence is deliberately not a claim of authenticity or validity."""

    state: Literal["present", "absent", "ambiguous"]
    evidence: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class FreeTextSpan:
    """One ordered narrative span with its exact source region."""

    text: str
    evidence: dict[str, Any]


@dataclass(frozen=True, slots=True)
class FreeTextExecution:
    """Bounded, ordered free-text spans without domain interpretation."""

    spans: tuple[FreeTextSpan, ...]


@dataclass(frozen=True, slots=True)
class HandwritingLine:
    """One handwriting line; ``text`` is absent when the executor abstains."""

    line_id: str
    text: str | None
    confidence: float
    abstained: bool
    evidence: dict[str, Any]


@dataclass(frozen=True, slots=True)
class HandwritingExecution:
    """Ordered handwriting transcription with line-level abstention retained."""

    lines: tuple[HandwritingLine, ...]


def _decimal(value: Any, *, context: str) -> Decimal:
    if not isinstance(value, str) or not value.strip():
        raise ElementExecutionError(f"{context} must be a non-empty decimal string")
    try:
        parsed = Decimal(value.replace(",", "").strip())
    except InvalidOperation as exc:
        raise ElementExecutionError(f"{context} is not a decimal") from exc
    if not parsed.is_finite():
        raise ElementExecutionError(f"{context} must be finite")
    return parsed


def _coerce(value: str, column: TableColumn) -> Any:
    if column.value_type == "text":
        return value.strip()
    if column.value_type == "integer":
        parsed = _decimal(value, context=f"table column {column.field}")
        if parsed != parsed.to_integral_value():
            raise ElementExecutionError(f"table column {column.field} must be an integer")
        return int(parsed)
    if column.value_type == "decimal":
        return format(_decimal(value, context=f"table column {column.field}"), ".2f")
    raise ElementExecutionError(f"Unsupported table value type: {column.value_type}")


def _cell_evidence(element: dict[str, Any], cell: dict[str, Any], row_type: str) -> dict[str, Any]:
    return {
        "element_id": element["element_id"],
        "page": element["page"],
        "bbox": cell.get("bbox"),
        "quote": cell.get("text", ""),
        "cell_id": cell["cell_id"],
        "row_type": row_type,
    }


def extract_table(
    parse_artifact: dict[str, Any],
    columns: tuple[TableColumn, ...],
    *,
    total_labels: tuple[str, ...] = ("TOTAL",),
) -> TableExecution:
    """Read all table elements using a type-supplied semantic column mapping.

    Header rows and total rows are retained as evidence but never treated as
    data.  A continuation table on a later page contributes more data rows
    without needing its own special executor.
    """
    if not columns or len({column.field for column in columns}) != len(columns):
        raise ElementExecutionError("Table mapping requires unique columns")
    if any(column.index < 0 for column in columns):
        raise ElementExecutionError("Table column indexes must be non-negative")
    max_index = max(column.index for column in columns)
    labels = {label.strip().upper() for label in total_labels if label.strip()}
    if not labels:
        raise ElementExecutionError("Table total labels must not be empty")

    rows: list[dict[str, Any]] = []
    data_evidence: list[dict[str, Any]] = []
    total_evidence: list[dict[str, Any]] = []
    evidence_by_column: dict[str, list[dict[str, Any]]] = {column.field: [] for column in columns}
    total_evidence_by_column: dict[str, list[dict[str, Any]]] = {
        column.field: [] for column in columns
    }
    for element in parse_artifact.get("elements", []):
        if element.get("kind") != "table":
            continue
        for row in element.get("rows", []):
            cells = row.get("cells", [])
            if not cells:
                continue
            declared = cells[0].get("row_type")
            values = [str(cell.get("text", "")).strip() for cell in cells]
            is_total = declared == "total" or any(value.upper() in labels for value in values)
            if declared == "header":
                continue
            if is_total:
                total_evidence.extend(_cell_evidence(element, cell, "total") for cell in cells)
                for column in columns:
                    if column.index < len(cells):
                        total_evidence_by_column[column.field].append(
                            _cell_evidence(element, cells[column.index], "total")
                        )
                continue
            if len(cells) <= max_index:
                raise ElementExecutionError(
                    f"Table {element.get('element_id')} has fewer columns than its cell mapping"
                )
            output: dict[str, Any] = {}
            for column in columns:
                cell = cells[column.index]
                output[column.field] = _coerce(str(cell.get("text", "")), column)
                evidence = _cell_evidence(element, cell, "data")
                data_evidence.append(evidence)
                evidence_by_column[column.field].append(evidence)
            rows.append(output)
    return TableExecution(
        tuple(rows), tuple(data_evidence), tuple(total_evidence),
        {key: tuple(value) for key, value in evidence_by_column.items()},
        {key: tuple(value) for key, value in total_evidence_by_column.items()},
    )


def derive_decimal_sum(
    rows: tuple[dict[str, Any], ...] | list[dict[str, Any]],
    source_key: str,
    evidence: tuple[dict[str, Any], ...] | list[dict[str, Any]],
    *,
    scale: int = 2,
) -> DerivedExecution:
    """Sum one declared numeric column with only its source-cell evidence."""
    if not rows:
        raise ElementExecutionError("Cannot derive a sum from no rows")
    if type(scale) is not int or not 0 <= scale <= 8:
        raise ElementExecutionError("Derived decimal scale must be an integer from 0 to 8")
    values: list[Decimal] = []
    for index, row in enumerate(rows):
        if source_key not in row:
            raise ElementExecutionError(f"Derived source key is missing from row {index}: {source_key}")
        values.append(_decimal(str(row[source_key]), context=f"derived source {source_key}"))
    if not evidence:
        raise ElementExecutionError("Derived values require source evidence")
    quantum = Decimal(1).scaleb(-scale)
    return DerivedExecution(
        format(sum(values, Decimal("0")).quantize(quantum), f".{scale}f"), tuple(evidence)
    )


def _element_evidence(element: dict[str, Any]) -> dict[str, Any]:
    return {
        "element_id": element["element_id"],
        "page": element["page"],
        "bbox": element.get("bbox"),
        "quote": element.get("text", ""),
    }


def classify_marks(
    parse_artifact: dict[str, Any], element_ids: tuple[str, ...] | list[str],
) -> tuple[MarkExecution, ...]:
    """Return canonical checkbox/mark states without interpreting their meaning."""
    wanted = set(element_ids)
    if not wanted:
        raise ElementExecutionError("Checkbox execution requires at least one mark element ID")
    elements = {item.get("element_id"): item for item in parse_artifact.get("elements", [])}
    missing = wanted - set(elements)
    if missing:
        raise ElementExecutionError(f"Checkbox mark elements are missing: {sorted(missing)}")
    results: list[MarkExecution] = []
    for element_id in element_ids:
        element = elements[element_id]
        if element.get("kind") != "mark_region":
            raise ElementExecutionError(f"Element {element_id} is not a mark region")
        state = element.get("mark_state")
        confidence = element.get("confidence")
        if state not in {"checked", "unchecked", "ambiguous", "obscured"}:
            raise ElementExecutionError(f"Element {element_id} has an invalid mark state")
        if confidence is not None and (type(confidence) not in {int, float} or not 0 <= confidence <= 1):
            raise ElementExecutionError(f"Element {element_id} has invalid mark confidence")
        results.append(MarkExecution(element_id, state, confidence, _element_evidence(element)))
    return tuple(results)


def detect_presence(
    parse_artifact: dict[str, Any],
    element_ids: tuple[str, ...] | list[str],
    *,
    allowed_kinds: tuple[str, ...] | list[str],
) -> PresenceExecution:
    """Determine visible presence only; ambiguity remains a first-class state."""
    if not element_ids or not allowed_kinds:
        raise ElementExecutionError("Presence execution requires element IDs and allowed kinds")
    elements = {item.get("element_id"): item for item in parse_artifact.get("elements", [])}
    evidence: list[dict[str, Any]] = []
    ambiguous = False
    for element_id in element_ids:
        element = elements.get(element_id)
        if element is None:
            continue
        if element.get("kind") not in set(allowed_kinds):
            raise ElementExecutionError(f"Element {element_id} has an unexpected presence kind")
        if element.get("kind") == "mark_region":
            state = element["mark_state"]
            if state in {"ambiguous", "obscured"}:
                ambiguous = True
                evidence.append(_element_evidence(element))
                continue
            if state == "unchecked":
                continue
        evidence.append(_element_evidence(element))
    if ambiguous:
        return PresenceExecution("ambiguous", tuple(evidence))
    return PresenceExecution("present" if evidence else "absent", tuple(evidence))


def _configured_element_ids(
    element_ids: tuple[str, ...] | list[str], *, context: str, maximum: int
) -> tuple[str, ...]:
    if not element_ids or len(element_ids) > maximum:
        raise ElementExecutionError(f"{context} requires from 1 to {maximum} element IDs")
    if any(not isinstance(element_id, str) or not element_id.strip() for element_id in element_ids):
        raise ElementExecutionError(f"{context} element IDs must be non-empty strings")
    if len(set(element_ids)) != len(element_ids):
        raise ElementExecutionError(f"{context} element IDs must be unique")
    return tuple(element_ids)


def extract_free_text(
    parse_artifact: dict[str, Any],
    element_ids: tuple[str, ...] | list[str],
    *,
    max_spans: int,
) -> FreeTextExecution:
    """Read only configured narrative regions, retaining their declared order."""
    if type(max_spans) is not int or not 1 <= max_spans <= 64:
        raise ElementExecutionError("Free-text max_spans must be an integer from 1 to 64")
    wanted = _configured_element_ids(element_ids, context="Free-text execution", maximum=max_spans)
    elements = {item.get("element_id"): item for item in parse_artifact.get("elements", [])}
    spans: list[FreeTextSpan] = []
    for element_id in wanted:
        element = elements.get(element_id)
        if element is None:
            raise ElementExecutionError(f"Free-text element is missing: {element_id}")
        if element.get("kind") != "text_block":
            raise ElementExecutionError(f"Free-text element {element_id} is not a text block")
        text = element.get("text")
        if not isinstance(text, str):
            raise ElementExecutionError(f"Free-text element {element_id} has invalid text")
        spans.append(FreeTextSpan(text, _element_evidence(element)))
    return FreeTextExecution(tuple(spans))


def transcribe_handwriting(
    parse_artifact: dict[str, Any],
    element_ids: tuple[str, ...] | list[str],
    *,
    minimum_confidence: float,
) -> HandwritingExecution:
    """Return declared handwriting candidates or explicit low-confidence abstentions."""
    if type(minimum_confidence) not in {int, float} or not 0 <= minimum_confidence <= 1:
        raise ElementExecutionError("Handwriting minimum_confidence must be a number from 0 to 1")
    wanted = _configured_element_ids(element_ids, context="Handwriting execution", maximum=64)
    elements = {item.get("element_id"): item for item in parse_artifact.get("elements", [])}
    lines: list[HandwritingLine] = []
    seen_line_ids: set[str] = set()
    for element_id in wanted:
        element = elements.get(element_id)
        if element is None:
            raise ElementExecutionError(f"Handwriting element is missing: {element_id}")
        if element.get("kind") != "handwriting_region":
            raise ElementExecutionError(f"Handwriting element {element_id} is not a handwriting region")
        region_lines = element.get("lines")
        if not isinstance(region_lines, list) or not region_lines:
            raise ElementExecutionError(f"Handwriting element {element_id} has no lines")
        for line in region_lines:
            line_id = line.get("line_id")
            text = line.get("text")
            confidence = line.get("confidence")
            if (not isinstance(line_id, str) or not line_id or line_id in seen_line_ids
                    or not isinstance(text, str)
                    or type(confidence) not in {int, float} or not 0 <= confidence <= 1):
                raise ElementExecutionError(f"Handwriting element {element_id} has an invalid line")
            seen_line_ids.add(line_id)
            evidence = {"element_id": element_id, "line_id": line_id, "page": element["page"],
                        "bbox": line.get("bbox"), "quote": text}
            abstained = confidence < minimum_confidence
            lines.append(HandwritingLine(line_id, None if abstained else text, float(confidence), abstained, evidence))
    return HandwritingExecution(tuple(lines))

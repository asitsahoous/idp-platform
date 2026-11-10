"""Best-effort field proposals for unknown documents (LLM + deterministic fallback)."""

from __future__ import annotations

import re
from typing import Any
from uuid import uuid4

from idp_platform.providers.model_gateway import ModelGateway, ModelRequest
from idp_platform.runtime.packet_stages import page_texts

_MAX_FIELDS = 20
_LABEL_LINE = re.compile(
    r"^\s*([A-Za-z][A-Za-z0-9 /&.-]{1,40})\s*[:\-]\s+(.+?)\s*$"
)
_STOP_LABELS = frozenset({
    "page", "date", "the", "and", "for", "with", "from", "this", "that",
})
_FIELD_SCHEMA = {
    "type": "object",
    "properties": {
        "fields": {
            "type": "array",
            "maxItems": 20,
            "items": {
                "type": "object",
                "properties": {
                    "field_id": {"type": "string"},
                    "label": {"type": "string"},
                    "definition": {"type": "string"},
                    "value_type": {"type": "string", "enum": ["string", "number", "date"]},
                    "value": {"type": "string"},
                    "evidence_quote": {"type": "string"},
                },
                "required": ["field_id", "label", "definition", "value"],
            },
        }
    },
    "required": ["fields"],
}


def _slug_field(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:80]
    return slug or "field"


def _guess_value_type(value: str) -> str:
    cleaned = value.strip()
    if re.fullmatch(r"-?\d[\d,]*(?:\.\d+)?", cleaned):
        return "number"
    if re.search(r"\d{4}-\d{2}-\d{2}", cleaned) or re.search(r"\d{1,2}/\d{1,2}/\d{2,4}", cleaned):
        return "date"
    return "string"


def mine_label_value_fields(parse_artifact: dict[str, Any]) -> list[dict[str, Any]]:
    """Pull Label: value lines from Docling/text blocks."""
    texts = page_texts(parse_artifact)
    seen: dict[str, dict[str, Any]] = {}
    for page in sorted(texts):
        for raw_line in texts[page].splitlines():
            match = _LABEL_LINE.match(raw_line)
            if not match:
                continue
            label, value = match.group(1).strip(), match.group(2).strip()
            if not value or label.lower() in _STOP_LABELS:
                continue
            field_id = _slug_field(label)
            if field_id in seen:
                continue
            seen[field_id] = {
                "field_id": field_id,
                "label": label.title() if label.islower() else label,
                "definition": f"{label} as it appears on this document.",
                "value_type": _guess_value_type(value),
                "value": value[:500],
                "evidence_quote": raw_line.strip()[:500],
            }
            if len(seen) >= _MAX_FIELDS:
                return list(seen.values())
    return list(seen.values())


def _normalize_llm_fields(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, dict):
        return []
    items = raw.get("fields")
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or item.get("field_id") or "").strip()
        field_id = _slug_field(str(item.get("field_id") or label))
        if not field_id or field_id in seen:
            continue
        seen.add(field_id)
        value = str(item.get("value") or "").strip()
        value_type = item.get("value_type") if item.get("value_type") in {"string", "number", "date"} else _guess_value_type(value)
        out.append({
            "field_id": field_id,
            "label": label[:80] or field_id.replace("_", " ").title(),
            "definition": str(item.get("definition") or f"{label} extracted from the document.")[:500],
            "value_type": value_type,
            "value": value[:500],
            "evidence_quote": str(item.get("evidence_quote") or "")[:500],
        })
        if len(out) >= _MAX_FIELDS:
            break
    return out


def llm_propose_fields(text: str, gateway: ModelGateway) -> list[dict[str, Any]]:
    request = ModelRequest(
        request_id=str(uuid4()),
        idempotency_key="onboarding-fields",
        model_profile="local-ollama-structured-v1",
        prompt_version="onboarding-fields-v1",
        system_prompt=(
            "Propose extractable metadata fields for an unknown document type. "
            "Return JSON only. Each field needs a snake_case field_id, a short label, "
            "a one-sentence definition, a value found in the text, and an evidence quote. "
            "Do not invent values that are not in the document. Cap at 20 fields."
        ),
        input={"document_text": text[:12000]},
        output_schema=_FIELD_SCHEMA,
    )
    response = gateway.invoke(request)
    return _normalize_llm_fields(response.output)


def propose_fields_from_parse(
    parse_artifact: dict[str, Any],
    *,
    model_gateway: ModelGateway | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Return (fields, source) where source is llm, deterministic, or none."""
    fallback = mine_label_value_fields(parse_artifact)
    if model_gateway is not None:
        texts = page_texts(parse_artifact)
        joined = "\n".join(texts[page] for page in sorted(texts))
        try:
            llm_fields = llm_propose_fields(joined, model_gateway)
        except Exception:
            llm_fields = []
        if llm_fields:
            by_id = {item["field_id"]: item for item in fallback}
            merged: list[dict[str, Any]] = []
            seen: set[str] = set()
            for item in llm_fields + fallback:
                if item["field_id"] in seen:
                    continue
                seen.add(item["field_id"])
                if not item.get("value") and item["field_id"] in by_id:
                    item = {**item, "value": by_id[item["field_id"]]["value"]}
                merged.append(item)
            return merged[:_MAX_FIELDS], "llm"
    if fallback:
        return fallback, "deterministic"
    return [], "none"

"""In-process tenant overlays that the classifier and field extractors consult."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

from idp_platform.domains.document_types import classification_markers

_tenant_ctx: ContextVar[str | None] = ContextVar("idp_learning_tenant", default=None)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9/&.-]{1,}")
_STOP = frozenset(
    "the a an of to and or for in on at by with no is are be this that from as per it will shall "
    "any page date name number address total amount value ltd llc inc co company".split()
)
_DECIMAL_FIELDS = frozenset({
    "invoice_total", "coverage_amount", "coverage_basis_percent", "gross_weight_kg",
})


def current_tenant() -> str | None:
    return _tenant_ctx.get()


@contextmanager
def tenant_scope(tenant_id: str | None) -> Iterator[None]:
    token = _tenant_ctx.set(tenant_id)
    try:
        yield
    finally:
        _tenant_ctx.reset(token)


def _sha(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def phrase_to_marker(phrase: str) -> str:
    cleaned = re.sub(r"\s+", " ", phrase.strip().lower())
    if not cleaned:
        raise ValueError("empty marker phrase")
    return r"\b" + r"\s+".join(re.escape(part) for part in cleaned.split(" ")) + r"\b"


def mine_type_markers(
    text: str,
    *,
    existing: tuple[str, ...] = (),
    competing_texts: tuple[str, ...] = (),
    limit: int = 4,
) -> tuple[str, ...]:
    """Pick short heading phrases that fire on this document and not on competitors."""
    lowered = text.lower()
    lines = [re.sub(r"\s+", " ", line.strip()) for line in lowered.splitlines() if line.strip()]
    candidates: list[str] = []
    for line in lines[:8]:
        tokens = [tok for tok in _TOKEN_RE.findall(line) if tok not in _STOP]
        if not tokens:
            continue
        if 1 < len(tokens) <= 4:
            candidates.append(" ".join(tokens[:4]))
        for width in (2, 3, 4):
            for start in range(0, max(0, len(tokens) - width + 1)):
                gram = " ".join(tokens[start:start + width])
                if gram not in candidates:
                    candidates.append(gram)
        # Unigrams are too broad for promotion; keep multi-word heading phrases.
    competing = tuple(item.lower() for item in competing_texts)
    selected: list[str] = []
    for phrase in candidates:
        try:
            marker = phrase_to_marker(phrase)
        except ValueError:
            continue
        if marker in existing or marker in selected:
            continue
        if not re.search(marker, lowered):
            continue
        if any(re.search(marker, other) for other in competing):
            continue
        selected.append(marker)
        if len(selected) >= limit:
            break
    return tuple(selected)


def mine_field_pattern(quote: str, value: str) -> str | None:
    """Turn a reviewer quote + corrected value into a capturing regex for that line.

    When the quote is a labelled line (``Label: ... value``), only the label prefix is
    kept so the pattern generalizes across held-out values and cities.
    """
    if not quote or not value:
        return None
    idx = quote.lower().find(str(value).strip().lower())
    if idx < 0:
        return None
    prefix = quote[:idx]
    if not prefix.strip():
        return None
    colon = prefix.find(":")
    if colon >= 0:
        prefix = prefix[: colon + 1]
    escaped = re.escape(prefix)
    escaped = escaped.replace(r"\ ", r"\s+")
    return escaped + r"(.+)"


def normalize_field_value(field_id: str, raw_value: str) -> str:
    cleaned = raw_value.strip()
    if field_id in _DECIMAL_FIELDS:
        cleaned = cleaned.replace(",", "")
        match = re.search(r"-?\d[\d,]*(?:\.\d+)?", cleaned)
        if match:
            return match.group(0).replace(",", "")
    if field_id in {"port_of_loading", "port_of_discharge"}:
        match = re.search(r"\(([A-Z]{5})\)", cleaned)
        if match:
            return match.group(1)
        if re.fullmatch(r"[A-Z]{5}", cleaned):
            return cleaned
    return cleaned


class OverlayRegistry:
    """Process-wide, tenant-keyed overlays. Empty by default so production stays pinned-only."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._markers: dict[str, dict[str, tuple[str, ...]]] = {}
        self._patterns: dict[str, dict[str, tuple[str, ...]]] = {}
        self._cells: dict[str, dict[tuple[str, str], tuple[str, ...]]] = {}
        self._extractable: dict[str, set[str]] = {}

    def reset(self, tenant_id: str | None = None) -> None:
        with self._lock:
            if tenant_id is None:
                self._markers.clear()
                self._patterns.clear()
                self._cells.clear()
                self._extractable.clear()
                return
            self._markers.pop(tenant_id, None)
            self._patterns.pop(tenant_id, None)
            self._cells.pop(tenant_id, None)
            self._extractable.pop(tenant_id, None)

    def activate_type_markers(self, tenant_id: str, document_type_id: str, markers: tuple[str, ...]) -> None:
        if not markers:
            return
        with self._lock:
            bucket = self._markers.setdefault(tenant_id, {})
            bucket[document_type_id] = tuple(dict.fromkeys((*bucket.get(document_type_id, ()), *markers)))

    def activate_field_patterns(self, tenant_id: str, field_id: str, patterns: tuple[str, ...]) -> None:
        if not patterns:
            return
        with self._lock:
            bucket = self._patterns.setdefault(tenant_id, {})
            bucket[field_id] = tuple(dict.fromkeys((*bucket.get(field_id, ()), *patterns)))

    def activate_cell_patterns(
        self, tenant_id: str, document_type_id: str, field_id: str, patterns: tuple[str, ...]
    ) -> None:
        if not patterns:
            return
        key = (document_type_id, field_id)
        with self._lock:
            bucket = self._cells.setdefault(tenant_id, {})
            bucket[key] = tuple(dict.fromkeys((*bucket.get(key, ()), *patterns)))

    def mark_extractable(self, tenant_id: str, document_type_id: str, extractable: bool = True) -> None:
        with self._lock:
            bucket = self._extractable.setdefault(tenant_id, set())
            if extractable:
                bucket.add(document_type_id)
            else:
                bucket.discard(document_type_id)

    def is_extractable(self, tenant_id: str | None, document_type_id: str | None) -> bool:
        if not tenant_id or not document_type_id:
            return False
        with self._lock:
            return document_type_id in self._extractable.get(tenant_id, set())

    def cell_patterns(self, tenant_id: str | None, document_type_id: str, field_id: str) -> tuple[str, ...]:
        if not tenant_id:
            return ()
        with self._lock:
            return self._cells.get(tenant_id, {}).get((document_type_id, field_id), ())

    def markers(self, tenant_id: str | None) -> dict[str, tuple[str, ...]]:
        if not tenant_id:
            return {}
        with self._lock:
            return dict(self._markers.get(tenant_id, {}))

    def field_patterns(self, tenant_id: str | None, field_id: str | None = None) -> tuple[str, ...]:
        if not tenant_id:
            return ()
        with self._lock:
            bucket = self._patterns.get(tenant_id, {})
            if field_id is None:
                return tuple(pattern for patterns in bucket.values() for pattern in patterns)
            return bucket.get(field_id, ())

    def snapshot(self, tenant_id: str | None) -> dict[str, Any]:
        if not tenant_id:
            return {"markers": {}, "field_patterns": {}, "cell_patterns": {}, "extractable": []}
        with self._lock:
            cells = {
                f"{type_id}/{field_id}": list(patterns)
                for (type_id, field_id), patterns in self._cells.get(tenant_id, {}).items()
            }
            return {
                "markers": {key: list(value) for key, value in self._markers.get(tenant_id, {}).items()},
                "field_patterns": {key: list(value) for key, value in self._patterns.get(tenant_id, {}).items()},
                "cell_patterns": cells,
                "extractable": sorted(self._extractable.get(tenant_id, set())),
            }


REGISTRY = OverlayRegistry()


def overlay_markers_for(tenant_id: str | None = None) -> dict[str, tuple[str, ...]]:
    return REGISTRY.markers(tenant_id if tenant_id is not None else current_tenant())


def overlay_field_patterns(
    field_id: str,
    tenant_id: str | None = None,
    document_type_id: str | None = None,
) -> tuple[str, ...]:
    tenant = tenant_id if tenant_id is not None else current_tenant()
    generic = REGISTRY.field_patterns(tenant, field_id)
    if not document_type_id:
        return generic
    cell = REGISTRY.cell_patterns(tenant, document_type_id, field_id)
    return tuple(dict.fromkeys((*cell, *generic)))


def overlay_digest_for(tenant_id: str | None = None) -> str:
    snap = REGISTRY.snapshot(tenant_id if tenant_id is not None else current_tenant())
    if not snap["markers"] and not snap["field_patterns"] and not snap.get("cell_patterns"):
        return ""
    return _sha(snap)


def effective_markers(tenant_id: str | None = None, extra: dict[str, tuple[str, ...]] | None = None) -> dict[str, tuple[str, ...]]:
    merged = {key: tuple(value) for key, value in classification_markers().items()}
    for source in (overlay_markers_for(tenant_id), extra or {}):
        for type_id, markers in source.items():
            merged[type_id] = tuple(dict.fromkeys((*merged.get(type_id, ()), *markers)))
    return merged

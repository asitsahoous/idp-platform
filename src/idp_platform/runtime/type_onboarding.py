"""Deterministic type-name inference for unknown-document onboarding."""

from __future__ import annotations

import re

from idp_platform.learning.overlays import mine_type_markers, phrase_to_marker

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_-]{0,79}$")
_WORD = re.compile(r"[a-z][a-z0-9/&.-]{1,}")
_EMAIL = re.compile(r"\S+@\S+")
_PHONE = re.compile(r"\+?\d[\d .\-()]{7,}\d")
_PERSON_STOP = frozenset({
    "jane", "john", "doe", "smith", "acme", "university", "ltd", "llc", "inc",
})
_TITLE_ALIASES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("curriculum", "vitae"), "curriculum_vitae", "Resume"),
    (("resume",), "curriculum_vitae", "Resume"),
    (("cv",), "curriculum_vitae", "Resume"),
    (("warehouse", "receipt"), "warehouse_receipt", "Warehouse Receipt"),
    (("storage", "ticket"), "warehouse_receipt", "Warehouse Receipt"),
)


def slug_type_id(phrase: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", phrase.lower()).strip("_")[:80]
    return slug or "unidentified_document"


def _clean_heading(line: str) -> str:
    text = _EMAIL.sub(" ", line)
    text = _PHONE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def infer_document_title(lines: list[str]) -> tuple[str, str]:
    """Return (type_id, display_name) from the first non-empty headings."""
    headings = [_clean_heading(line) for line in lines if line and line.strip()]
    lowered = [line.lower() for line in headings[:8]]
    joined_tokens: list[str] = []
    for line in lowered:
        joined_tokens.extend(_WORD.findall(line))
    for aliases, type_id, display in _TITLE_ALIASES:
        if any(
            all(alias in tokens for alias in aliases)
            for tokens in (_WORD.findall(line) for line in lowered)
        ) or all(alias in joined_tokens for alias in aliases):
            return type_id, display
    for line, original in zip(lowered, headings[:8]):
        tokens = [tok for tok in _WORD.findall(line) if tok not in _PERSON_STOP]
        if 1 <= len(tokens) <= 6:
            display = original.title() if original.islower() else original
            return slug_type_id(" ".join(tokens[:4])), display[:80] or "Unidentified document"
    if joined_tokens:
        filtered = [tok for tok in joined_tokens if tok not in _PERSON_STOP][:4]
        if filtered:
            return slug_type_id(" ".join(filtered)), " ".join(part.title() for part in filtered)
    return "unidentified_document", "Unidentified document"


def suggest_type_markers(text: str, type_id: str, display_name: str) -> tuple[str, ...]:
    """At least two heading-like markers so MIN_EVIDENCE can fire later."""
    mined = list(mine_type_markers(text, limit=8))
    extras: list[str] = []
    for phrase in (display_name, type_id.replace("_", " ")):
        try:
            extras.append(phrase_to_marker(phrase))
        except ValueError:
            continue
    merged = tuple(dict.fromkeys((*mined, *extras)))
    if len(merged) >= 2:
        return merged[:8]
    fallback = (
        phrase_to_marker(type_id.replace("_", " ")) if type_id != "unidentified_document" else r"\bunidentified\b",
        r"\bdocument\b",
    )
    return tuple(dict.fromkeys((*merged, *fallback)))[:8]

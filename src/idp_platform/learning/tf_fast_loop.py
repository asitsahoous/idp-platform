"""Fast continual-learning loop over the committed Trade Finance parse artifacts.

The worker/fixture path keys fields by synthetic element ids, so a first pass on the
canonical samples is already strong. This loop measures the *regex* path that the
fast overlay plane actually updates:

1. Strip fixture element ids (force label/value search).
2. Rewrite a subset of labels to unseen variants (the "new issuer layout" case).
3. Score held-out, capture GOLD on train errors, promote tenant overlays, re-score.

No model is called. Cost stays at $0; the only spend is CPU for regex + marker mining.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from idp_platform.domains.document_types import classification_markers
from idp_platform.fixtures.declarative import _FIELD_REGEX_ALIASES, _normalize_extracted_value
from idp_platform.learning.overlays import (
    REGISTRY,
    effective_markers,
    mine_field_pattern,
    mine_type_markers,
    normalize_field_value,
    overlay_field_patterns,
    overlay_markers_for,
    phrase_to_marker,
)
from idp_platform.runtime.packet_stages import MIN_EVIDENCE, page_texts

SAMPLES_DIR = Path(__file__).resolve().parents[3] / "samples" / "trade_finance"

# Extra gold patterns for types whose fixture harness is table-shaped, so the loop
# still has a labelled line to learn when those labels drift.
_GOLD_PATTERNS: dict[str, tuple[str, ...]] = {
    **{key: tuple(value) for key, value in _FIELD_REGEX_ALIASES.items()},
    "bl_number": (r"B/L No:\s*([^\n\r]+)",),
    "packing_list_number": (r"Packing List No:\s*([^\n\r]+)",),
}

_FIELDS_BY_TYPE: dict[str, tuple[str, ...]] = {
    "commercial_invoice": (
        "invoice_number", "beneficiary_name", "currency", "invoice_total",
        "port_of_loading", "port_of_discharge",
    ),
    "insurance_document": (
        "insurance_document_number", "insurer_name", "insured_name",
        "coverage_amount", "coverage_basis_percent",
    ),
    "certificate_of_origin": ("certificate_number", "beneficiary_name", "country_of_origin"),
    "bill_of_lading": ("bl_number",),
    "packing_list": ("packing_list_number",),
}

# Unseen issuer layouts: each rewrite removes a pinned classifier marker *and* a
# contract regex so iteration 0 is a genuine miss, then GOLD overlays recover it.
_LINE_REWRITES: tuple[tuple[str, str], ...] = (
    (r"^Invoice No:", "Inv. Ref. No:"),
    (r"^Invoice Total:", "Amount Due:"),
    (r"^Seller / Beneficiary:", "Payee:"),
    (r"^Policy / Certificate No:", "Marine Policy ID:"),
    (r"^Insurer:", "Underwriter:"),
    (r"^Insured / Beneficiary:", "Covered Party:"),
    (r"^Sum Insured:", "Coverage Limit:"),
    (r"^Coverage Basis:", "Cover Ratio:"),
    (r"^Certificate No:", "Origin Cert ID:"),
    (r"^Exporter / Beneficiary:", "Shipper:"),
    (r"^Country of Origin:", "Goods Origin:"),
    (r"^HOUSE BILL OF LADING", "OCEAN WAYBILL"),
    (r"^B/L No:", "Ocean Waybill No:"),
    (r"^Notify Party:", "Advise Party:"),
    (r"^Vessel:", "Ship:"),
    (r"^Consignee:", "To Order Of:"),
    (r"^Packing List No:", "Carton Schedule No:"),
    (r"^Beneficiary:", "Account Party:"),
    (r"Gross Weight follows", "Mass follows"),
    (r"^Total Cartons:", "Total Cases:"),
    (r" CARTONS,", " CASES,"),
    (r"Origin Criterion", "Criterion Mark"),
)


def _search_field(artifact: dict[str, Any], field_id: str, extra_patterns: tuple[str, ...] = ()) -> str | None:
    patterns = tuple(dict.fromkeys((*extra_patterns, *_GOLD_PATTERNS.get(field_id, ()))))
    for pattern in patterns:
        compiled = re.compile(pattern, flags=re.IGNORECASE)
        for el in artifact.get("elements", []):
            if not isinstance(el, dict) or not isinstance(el.get("text"), str):
                continue
            for line in el["text"].splitlines() or [el["text"]]:
                match = compiled.search(line.strip())
                if match and match.lastindex and match.group(1) is not None:
                    value = _normalize_extracted_value(field_id, match.group(1))
                    if value:
                        return normalize_field_value(field_id, value)
    return None


def gold_fields(artifact: dict[str, Any], document_type_id: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for field_id in _FIELDS_BY_TYPE.get(document_type_id, ()):
        value = _search_field(artifact, field_id)
        if value:
            fields[field_id] = value
    return fields


def rewrite_variant(artifact: dict[str, Any]) -> dict[str, Any]:
    """Produce a same-bytes-layout document whose labels the pinned rules do not know."""
    cloned = json.loads(json.dumps(artifact))
    for index, el in enumerate(cloned.get("elements", [])):
        if not isinstance(el, dict):
            continue
        el["element_id"] = f"loop-e{index + 1}"
        text = el.get("text")
        if not isinstance(text, str):
            continue
        for pattern, replacement in _LINE_REWRITES:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        el["text"] = text
    return cloned


def strip_fixture_ids(artifact: dict[str, Any]) -> dict[str, Any]:
    cloned = json.loads(json.dumps(artifact))
    for index, el in enumerate(cloned.get("elements", [])):
        if isinstance(el, dict):
            el["element_id"] = f"loop-e{index + 1}"
    return cloned


def document_text(artifact: dict[str, Any]) -> str:
    texts = page_texts(artifact)
    return "\n".join(texts[page] for page in sorted(texts))


def classify_artifact(artifact: dict[str, Any], tenant_id: str) -> str | None:
    text = document_text(artifact)
    markers = effective_markers(tenant_id)
    scores = {
        type_id: sum(1 for marker in markers.get(type_id, ()) if re.search(marker, text))
        for type_id in markers
    }
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    top = ranked[0][1] if ranked else 0
    tied = tuple(type_id for type_id, score in ranked if score == top and score > 0)
    if top >= MIN_EVIDENCE and len(tied) == 1:
        runner_up = ranked[1][1] if len(ranked) > 1 else 0
        if top > runner_up:
            return ranked[0][0]
    return None


def extract_fields(artifact: dict[str, Any], field_ids: tuple[str, ...] | list[str], tenant_id: str) -> dict[str, str | None]:
    return {
        field_id: _search_field(artifact, field_id, overlay_field_patterns(field_id, tenant_id))
        for field_id in field_ids
    }


def load_tf_documents(samples_dir: Path | None = None) -> list[dict[str, Any]]:
    root = samples_dir or SAMPLES_DIR
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    documents: list[dict[str, Any]] = []
    per_type: dict[str, int] = {}
    for row in manifest["samples"]:
        path = root / row["file"]
        if not path.is_file():
            continue
        original = json.loads(path.read_text(encoding="utf-8"))
        type_id = row["document_type_id"]
        gold = gold_fields(original, type_id)
        variant = rewrite_variant(original)
        count = per_type.get(type_id, 0)
        per_type[type_id] = count + 1
        split = "train" if count % 2 == 0 else "heldout"
        documents.append({
            "id": path.stem,
            "file": row["file"],
            "split": split,
            "document_type_id": type_id,
            "flaw": row.get("flaw"),
            "artifact": variant,
            "canonical": strip_fixture_ids(original),
            "fields": gold,
        })
    return documents


@dataclass
class LoopMetrics:
    iteration: int
    type_correct: int
    type_total: int
    element_correct: int
    element_total: int
    promoted_type_markers: int = 0
    promoted_field_patterns: int = 0
    elapsed_ms: int = 0
    model_calls: int = 0
    estimated_usd: float = 0.0

    @property
    def type_accuracy(self) -> float:
        return self.type_correct / self.type_total if self.type_total else 0.0

    @property
    def element_accuracy(self) -> float:
        return self.element_correct / self.element_total if self.element_total else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "iteration": self.iteration,
            "type_correct": self.type_correct,
            "type_total": self.type_total,
            "type_accuracy": round(self.type_accuracy, 4),
            "element_correct": self.element_correct,
            "element_total": self.element_total,
            "element_accuracy": round(self.element_accuracy, 4),
            "promoted_type_markers": self.promoted_type_markers,
            "promoted_field_patterns": self.promoted_field_patterns,
            "elapsed_ms": self.elapsed_ms,
            "model_calls": self.model_calls,
            "estimated_usd": self.estimated_usd,
        }


@dataclass
class TradeFinanceFastLoop:
    tenant_id: str
    documents: list[dict[str, Any]]
    pending_type: list[dict[str, Any]] = field(default_factory=list)
    pending_element: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_samples(cls, tenant_id: str, samples_dir: Path | None = None) -> "TradeFinanceFastLoop":
        return cls(tenant_id=tenant_id, documents=load_tf_documents(samples_dir))

    def split(self, name: str) -> list[dict[str, Any]]:
        return [doc for doc in self.documents if doc.get("split") == name]

    def score(self, iteration: int, *, canonical: bool = False, documents: list[dict[str, Any]] | None = None) -> LoopMetrics:
        docs = documents if documents is not None else self.split("heldout")
        started = time.perf_counter()
        type_correct = 0
        element_correct = 0
        element_total = 0
        for doc in docs:
            artifact = doc["canonical"] if canonical else doc["artifact"]
            predicted = classify_artifact(artifact, self.tenant_id)
            if predicted == doc["document_type_id"]:
                type_correct += 1
            expected_fields = doc.get("fields") or {}
            extracted = extract_fields(artifact, tuple(expected_fields), self.tenant_id)
            for field_id, expected in expected_fields.items():
                element_total += 1
                actual = extracted.get(field_id)
                if actual is not None and normalize_field_value(field_id, str(actual)) == normalize_field_value(
                    field_id, str(expected)
                ):
                    element_correct += 1
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return LoopMetrics(
            iteration=iteration,
            type_correct=type_correct,
            type_total=len(docs),
            element_correct=element_correct,
            element_total=element_total,
            elapsed_ms=elapsed_ms,
        )

    def capture_corrections(self, documents: list[dict[str, Any]] | None = None) -> dict[str, int]:
        docs = documents if documents is not None else self.split("train")
        type_captured = 0
        element_captured = 0
        for doc in docs:
            predicted = classify_artifact(doc["artifact"], self.tenant_id)
            if predicted != doc["document_type_id"]:
                self.pending_type.append({
                    "document_id": doc["id"],
                    "document_type_id": doc["document_type_id"],
                    "text": document_text(doc["artifact"]),
                })
                type_captured += 1
            expected_fields = doc.get("fields") or {}
            extracted = extract_fields(doc["artifact"], tuple(expected_fields), self.tenant_id)
            for field_id, expected in expected_fields.items():
                actual = extracted.get(field_id)
                if actual is not None and normalize_field_value(field_id, str(actual)) == normalize_field_value(
                    field_id, str(expected)
                ):
                    continue
                quote = _quote_for_value(document_text(doc["artifact"]), str(expected), doc["artifact"])
                pattern = mine_field_pattern(quote, str(expected)) if quote else None
                if pattern is None:
                    continue
                self.pending_element.append({
                    "document_id": doc["id"],
                    "field_id": field_id,
                    "pattern": pattern,
                })
                element_captured += 1
        return {"type": type_captured, "element": element_captured}

    def promote(self) -> dict[str, int]:
        competing: dict[str, list[str]] = {}
        for item in self.pending_type:
            competing.setdefault(item["document_type_id"], []).append(item["text"])
        marker_count = 0
        pinned = classification_markers()
        for type_id, texts in competing.items():
            others = tuple(
                item["text"] for item in self.pending_type if item["document_type_id"] != type_id
            )
            existing = tuple(pinned.get(type_id, ())) + overlay_markers_for(self.tenant_id).get(type_id, ())
            votes: Counter[str] = Counter()
            for text in texts:
                for marker in mine_type_markers(text, existing=existing, competing_texts=others, limit=8):
                    votes[marker] += 1
            shared = _shared_label_markers(texts)
            # Promote only phrases that fire on every train document of this type so
            # overlays generalize to held-out issuers/ports instead of memorizing a deal.
            unanimous = tuple(
                marker
                for marker, count in votes.most_common()
                if count == len(texts) and not re.search(r"\d", marker)
            )
            markers = tuple(dict.fromkeys((*shared, *unanimous)))[:6]
            if markers:
                REGISTRY.activate_type_markers(self.tenant_id, type_id, markers)
                marker_count += len(markers)
        pattern_count = 0
        by_field: dict[str, list[str]] = {}
        for item in self.pending_element:
            by_field.setdefault(item["field_id"], []).append(item["pattern"])
        for field_id, patterns in by_field.items():
            unique = tuple(dict.fromkeys(patterns))
            REGISTRY.activate_field_patterns(self.tenant_id, field_id, unique)
            pattern_count += len(unique)
        self.pending_type.clear()
        self.pending_element.clear()
        return {"type_markers": marker_count, "field_patterns": pattern_count}

    def run(self, iterations: int = 2) -> list[LoopMetrics]:
        REGISTRY.reset(self.tenant_id)
        history: list[LoopMetrics] = []
        history.append(self.score(0))
        for step in range(1, iterations + 1):
            self.capture_corrections()
            promoted = self.promote()
            metrics = self.score(step)
            metrics.promoted_type_markers = promoted["type_markers"]
            metrics.promoted_field_patterns = promoted["field_patterns"]
            history.append(metrics)
        return history


def _shared_label_markers(texts: list[str]) -> tuple[str, ...]:
    """Intersect pre-colon labels so 'Inv. Ref. No' promotes instead of a port city."""
    buckets: list[set[str]] = []
    for text in texts:
        labels: set[str] = set()
        for line in text.splitlines():
            if ":" not in line:
                continue
            label = re.sub(r"\s+", " ", line.split(":", 1)[0]).strip()
            tokens = [tok for tok in label.split(" ") if tok]
            if not (1 <= len(tokens) <= 5) or any(ch.isdigit() for ch in label):
                continue
            try:
                labels.add(phrase_to_marker(label))
            except ValueError:
                continue
        buckets.append(labels)
    if not buckets:
        return ()
    shared = buckets[0].intersection(*buckets[1:]) if len(buckets) > 1 else buckets[0]
    return tuple(sorted(shared))


def _quote_for_value(text: str, value: str, artifact: dict[str, Any]) -> str | None:
    needle = value.strip().lower()
    for element in artifact.get("elements", []):
        blob = element.get("text") if isinstance(element, dict) else None
        if not isinstance(blob, str):
            continue
        for line in blob.splitlines() or [blob]:
            if needle in line.lower():
                return line.strip()
    for line in text.splitlines() or [text]:
        if needle in line.lower():
            return line.strip()
    return None


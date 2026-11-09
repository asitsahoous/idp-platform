"""Closed continual-learning loops: capture → promote overlays → re-measure accuracy and cost."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from typing import Any

from idp_platform.contracts.packet import StageDisposition
from idp_platform.domains.document_types import classification_markers
from idp_platform.evaluation.cost import fully_loaded_cost_per_accepted_page
from idp_platform.learning.overlays import (
    REGISTRY,
    mine_field_pattern,
    mine_type_markers,
    normalize_field_value,
    overlay_markers_for,
    tenant_scope,
)
from idp_platform.runtime.packet_stages import classify, page_texts

CORPUS_PATH = Path(__file__).resolve().parents[3] / "samples" / "continual_learning" / "loop_corpus.json"

# Platform-element mechanics that may transfer across document types.
_ELEMENT_SKILL_FIELDS = frozenset({"vessel_name"})

# ASSUMED tariff, not measured. Review minutes and rates are planning inputs; only
# accuracy, auto-accept counts and measured_seconds are observed in the run.
COST_TARIFF = {
    "reviewer_hourly_rate": "45",
    "compute_cost_per_page": "0.03",
    "model_cost_per_missed_field": "0.008",
    "overhead_per_page": "0.12",
    "type_review_minutes": "4.0",
    "field_review_minutes": "1.25",
}


def load_corpus(path: Path | None = None) -> dict[str, Any]:
    target = path or CORPUS_PATH
    return json.loads(target.read_text(encoding="utf-8"))


def parse_artifact_for(document: dict[str, Any]) -> dict[str, Any]:
    elements = document.get("elements")
    if not isinstance(elements, list) or not elements:
        text = document["text"]
        elements = [{
            "element_id": f"{document['id']}-e1",
            "page": 1,
            "kind": "text_block",
            "text": text,
            "bbox": [0, 0, 100, 100],
        }]
    pages = sorted({int(el.get("page", 1)) for el in elements if isinstance(el, dict)})
    return {
        "artifact_id": document["id"],
        "source_sha256": "0" * 64,
        "pages": [{"page_number": page} for page in pages or [1]],
        "elements": elements,
    }


def document_text(document: dict[str, Any]) -> str:
    artifact = parse_artifact_for(document)
    texts = page_texts(artifact)
    return "\n".join(texts[page] for page in sorted(texts))


def classify_document(document: dict[str, Any], tenant_id: str) -> str | None:
    with tenant_scope(tenant_id):
        from idp_platform.learning.overlays import effective_markers

        markers = effective_markers(tenant_id)
        result = classify(document_text(document), tuple(sorted(markers)), extra_markers=markers)
    if result.disposition is StageDisposition.KNOWN:
        return result.document_type_id
    return None


def extract_fields(document: dict[str, Any], tenant_id: str) -> dict[str, str | None]:
    from idp_platform.fixtures.declarative import search_text_field

    artifact = parse_artifact_for(document)
    expected = document.get("fields") or {}
    with tenant_scope(tenant_id):
        return {
            field_id: search_text_field(
                artifact, {"field_id": field_id, "document_type_id": document["document_type_id"]}
            )[0]
            for field_id in expected
        }


def _field_match(field_id: str, actual: Any, expected: Any) -> bool:
    if actual is None:
        return False
    return normalize_field_value(field_id, str(actual)) == normalize_field_value(field_id, str(expected))


@dataclass
class LoopMetrics:
    iteration: int
    wave: int | None
    type_correct: int
    type_total: int
    element_correct: int
    element_total: int
    auto_accepted: int
    review_required: int
    missed_fields: int
    pages_processed: int
    accepted_pages: int
    review_minutes: float
    model_cost: float
    compute_cost: float
    overhead: float
    total_cost: float
    cost_per_processed_page: float
    cost_per_accepted_page: float | None
    measured_seconds: float = 0.0
    promoted_type_markers: int = 0
    promoted_cell_patterns: int = 0
    promoted_element_patterns: int = 0
    trained_document_ids: tuple[str, ...] = ()

    @property
    def type_accuracy(self) -> float:
        return self.type_correct / self.type_total if self.type_total else 0.0

    @property
    def element_accuracy(self) -> float:
        return self.element_correct / self.element_total if self.element_total else 0.0

    @property
    def auto_accept_rate(self) -> float:
        return self.auto_accepted / self.pages_processed if self.pages_processed else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "iteration": self.iteration,
            "wave": self.wave,
            "type_correct": self.type_correct,
            "type_total": self.type_total,
            "type_accuracy": round(self.type_accuracy, 4),
            "element_correct": self.element_correct,
            "element_total": self.element_total,
            "element_accuracy": round(self.element_accuracy, 4),
            "auto_accepted": self.auto_accepted,
            "review_required": self.review_required,
            "auto_accept_rate": round(self.auto_accept_rate, 4),
            "missed_fields": self.missed_fields,
            "pages_processed": self.pages_processed,
            "accepted_pages": self.accepted_pages,
            "review_minutes": round(self.review_minutes, 4),
            "model_cost": round(self.model_cost, 6),
            "compute_cost": round(self.compute_cost, 6),
            "overhead": round(self.overhead, 6),
            "total_cost": round(self.total_cost, 6),
            "cost_per_processed_page": round(self.cost_per_processed_page, 6),
            "cost_per_accepted_page": (
                round(self.cost_per_accepted_page, 6) if self.cost_per_accepted_page is not None else None
            ),
            "measured_seconds": round(self.measured_seconds, 6),
            "measured_seconds_per_page": round(self.measured_seconds / self.pages_processed, 6)
            if self.pages_processed else 0.0,
            "promoted_type_markers": self.promoted_type_markers,
            "promoted_cell_patterns": self.promoted_cell_patterns,
            "promoted_element_patterns": self.promoted_element_patterns,
            "trained_document_ids": list(self.trained_document_ids),
        }


@dataclass
class ContinualLearningLoop:
    tenant_id: str
    documents: list[dict[str, Any]]
    pending_type: list[dict[str, Any]] = field(default_factory=list)
    pending_element: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_corpus(cls, tenant_id: str, path: Path | None = None) -> "ContinualLearningLoop":
        corpus = load_corpus(path)
        return cls(tenant_id=tenant_id, documents=list(corpus["documents"]))

    def split(self, name: str) -> list[dict[str, Any]]:
        return [doc for doc in self.documents if doc.get("split") == name]

    def waves(self) -> list[tuple[int, list[dict[str, Any]]]]:
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        unnumbered: list[dict[str, Any]] = []
        for doc in self.split("train"):
            wave = doc.get("wave")
            if isinstance(wave, int):
                grouped[wave].append(doc)
            else:
                unnumbered.append(doc)
        if grouped:
            return [(wave, grouped[wave]) for wave in sorted(grouped)]
        return [(1, unnumbered)] if unnumbered else []

    def score(self, iteration: int, *, wave: int | None = None) -> LoopMetrics:
        docs = self.split("heldout")
        type_correct = 0
        element_correct = 0
        element_total = 0
        missed_fields = 0
        auto_accepted = 0
        review_minutes = 0.0
        measured_seconds = 0.0
        type_review = float(COST_TARIFF["type_review_minutes"])
        field_review = float(COST_TARIFF["field_review_minutes"])
        model_unit = float(COST_TARIFF["model_cost_per_missed_field"])
        for doc in docs:
            started = perf_counter()
            predicted = classify_document(doc, self.tenant_id)
            type_ok = predicted == doc["document_type_id"]
            if type_ok:
                type_correct += 1
            expected_fields = doc.get("fields") or {}
            extracted = extract_fields(doc, self.tenant_id) if expected_fields else {}
            measured_seconds += perf_counter() - started
            field_misses = 0
            for field_id, expected in expected_fields.items():
                element_total += 1
                if _field_match(field_id, extracted.get(field_id), expected):
                    element_correct += 1
                else:
                    field_misses += 1
                    missed_fields += 1
            if type_ok and field_misses == 0:
                auto_accepted += 1
            elif not type_ok:
                review_minutes += type_review
            else:
                review_minutes += field_misses * field_review
        pages = len(docs)
        accepted = auto_accepted
        compute = pages * float(COST_TARIFF["compute_cost_per_page"])
        model_cost = missed_fields * model_unit
        overhead = pages * float(COST_TARIFF["overhead_per_page"])
        inputs = {
            "pages_processed": pages,
            "accepted_pages": accepted,
            "model_cost": f"{model_cost:.6f}",
            "compute_cost": f"{compute:.6f}",
            "review_minutes": f"{review_minutes:.6f}",
            "reviewer_hourly_rate": COST_TARIFF["reviewer_hourly_rate"],
            "overhead_allocation": f"{overhead:.6f}",
        }
        measured = fully_loaded_cost_per_accepted_page(inputs)
        total = float(Decimal(str(measured["total_cost"])))
        per_accepted = float(measured["value"]) if measured.get("value") is not None else None
        return LoopMetrics(
            iteration=iteration,
            wave=wave,
            type_correct=type_correct,
            type_total=pages,
            element_correct=element_correct,
            element_total=element_total,
            auto_accepted=auto_accepted,
            review_required=pages - auto_accepted,
            missed_fields=missed_fields,
            pages_processed=pages,
            accepted_pages=accepted,
            review_minutes=review_minutes,
            model_cost=model_cost,
            compute_cost=compute,
            overhead=overhead,
            total_cost=total,
            cost_per_processed_page=total / pages if pages else 0.0,
            cost_per_accepted_page=per_accepted,
            measured_seconds=measured_seconds,
        )

    def capture_corrections(self, documents: list[dict[str, Any]] | None = None) -> dict[str, int]:
        """Record reviewer GOLD labels for every train error. Capture does not mutate runtime."""
        docs = documents if documents is not None else self.split("train")
        type_captured = 0
        element_captured = 0
        for doc in docs:
            predicted = classify_document(doc, self.tenant_id)
            if predicted != doc["document_type_id"]:
                self.pending_type.append({
                    "document_id": doc["id"],
                    "document_type_id": doc["document_type_id"],
                    "text": document_text(doc),
                })
                type_captured += 1
            expected_fields = doc.get("fields") or {}
            extracted = extract_fields(doc, self.tenant_id) if expected_fields else {}
            artifact = parse_artifact_for(doc)
            joined = document_text(doc)
            for field_id, expected in expected_fields.items():
                if _field_match(field_id, extracted.get(field_id), expected):
                    continue
                quote = _quote_for_value(joined, str(expected), artifact)
                pattern = mine_field_pattern(quote, str(expected)) if quote else None
                if pattern is None:
                    continue
                self.pending_element.append({
                    "document_id": doc["id"],
                    "document_type_id": doc["document_type_id"],
                    "field_id": field_id,
                    "pattern": pattern,
                })
                element_captured += 1
        return {"type": type_captured, "element": element_captured}

    def promote(self) -> dict[str, int]:
        """Human-approval analogue: install overlays mined from captured GOLD corrections."""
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
                for marker in mine_type_markers(
                    text, existing=existing, competing_texts=others, limit=8
                ):
                    votes[marker] += 1
            threshold = 1 if len(texts) == 1 else max(2, (len(texts) + 1) // 2)
            markers = tuple(marker for marker, count in votes.most_common() if count >= threshold)[:4]
            if markers:
                REGISTRY.activate_type_markers(self.tenant_id, type_id, markers)
                marker_count += len(markers)
        cell_count = 0
        element_count = 0
        by_cell: dict[tuple[str, str], list[str]] = defaultdict(list)
        by_field: dict[str, list[str]] = defaultdict(list)
        for item in self.pending_element:
            by_cell[(item["document_type_id"], item["field_id"])].append(item["pattern"])
            by_field[item["field_id"]].append(item["pattern"])
        for (type_id, field_id), patterns in by_cell.items():
            unique = tuple(dict.fromkeys(patterns))
            REGISTRY.activate_cell_patterns(self.tenant_id, type_id, field_id, unique)
            cell_count += len(unique)
        for field_id, patterns in by_field.items():
            if field_id not in _ELEMENT_SKILL_FIELDS:
                continue
            unique = tuple(dict.fromkeys(patterns))
            REGISTRY.activate_field_patterns(self.tenant_id, field_id, unique)
            element_count += len(unique)
        self.pending_type.clear()
        self.pending_element.clear()
        return {
            "type_markers": marker_count,
            "cell_patterns": cell_count,
            "element_patterns": element_count,
        }

    def run(self, iterations: int | None = None) -> list[LoopMetrics]:
        """Score held-out, then capture+promote one training wave at a time."""
        REGISTRY.reset(self.tenant_id)
        history: list[LoopMetrics] = [self.score(0, wave=0)]
        waves = self.waves()
        if iterations is not None:
            waves = waves[:iterations]
        for step, (wave_id, docs) in enumerate(waves, start=1):
            self.capture_corrections(docs)
            promoted = self.promote()
            metrics = self.score(step, wave=wave_id)
            metrics.promoted_type_markers = promoted["type_markers"]
            metrics.promoted_cell_patterns = promoted["cell_patterns"]
            metrics.promoted_element_patterns = promoted["element_patterns"]
            metrics.trained_document_ids = tuple(doc["id"] for doc in docs)
            history.append(metrics)
        return history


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

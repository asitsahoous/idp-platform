"""Closed continual-learning loops: capture → promote overlays → re-measure accuracy."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from idp_platform.contracts.packet import StageDisposition
from idp_platform.domains.document_types import classification_markers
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
            field_id: search_text_field(artifact, {"field_id": field_id})[0]
            for field_id in expected
        }


@dataclass
class LoopMetrics:
    iteration: int
    type_correct: int
    type_total: int
    element_correct: int
    element_total: int
    promoted_type_markers: int = 0
    promoted_field_patterns: int = 0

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

    def score(self, iteration: int, documents: list[dict[str, Any]] | None = None) -> LoopMetrics:
        docs = documents if documents is not None else self.split("heldout")
        type_correct = 0
        element_correct = 0
        element_total = 0
        for doc in docs:
            predicted = classify_document(doc, self.tenant_id)
            if predicted == doc["document_type_id"]:
                type_correct += 1
            expected_fields = doc.get("fields") or {}
            extracted = extract_fields(doc, self.tenant_id) if expected_fields else {}
            for field_id, expected in expected_fields.items():
                element_total += 1
                actual = extracted.get(field_id)
                if actual is not None and normalize_field_value(field_id, str(actual)) == normalize_field_value(
                    field_id, str(expected)
                ):
                    element_correct += 1
        return LoopMetrics(
            iteration=iteration,
            type_correct=type_correct,
            type_total=len(docs),
            element_correct=element_correct,
            element_total=element_total,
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
                actual = extracted.get(field_id)
                if actual is not None and normalize_field_value(field_id, str(actual)) == normalize_field_value(
                    field_id, str(expected)
                ):
                    continue
                quote = _quote_for_value(joined, str(expected), artifact)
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
            threshold = max(1, (len(texts) + 1) // 2)
            markers = tuple(marker for marker, count in votes.most_common() if count >= threshold)[:4]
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
        """Score held-out, then capture+promote train errors, repeating."""
        REGISTRY.reset(self.tenant_id)
        history: list[LoopMetrics] = []
        baseline = self.score(0)
        history.append(baseline)
        for step in range(1, iterations + 1):
            self.capture_corrections()
            promoted = self.promote()
            metrics = self.score(step)
            metrics.promoted_type_markers = promoted["type_markers"]
            metrics.promoted_field_patterns = promoted["field_patterns"]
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

"""Measure type/element accuracy and fully loaded cost across learning waves."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from idp_platform.learning.loop import COST_TARIFF, ContinualLearningLoop
from idp_platform.learning.overlays import REGISTRY

RESULTS_PATH = Path(__file__).resolve().parents[1] / "samples" / "continual_learning" / "eval_results.json"


def main() -> int:
    tenant = "continual-learning-eval"
    REGISTRY.reset(tenant)
    loop = ContinualLearningLoop.from_corpus(tenant)
    history = loop.run()
    payload = {
        "tenant_id": tenant,
        "train_documents": len(loop.split("train")),
        "heldout_documents": len(loop.split("heldout")),
        "waves": len(loop.waves()),
        "cost_basis": (
            "MODELED. Review minutes, reviewer rate, compute, overhead and model fallback rates are "
            "assumed planning inputs (cost_tariff). Accuracy, auto-accept counts and measured_seconds "
            "are observed by running the classifier and extractors on the held-out pages. No LLM or "
            "Docling call is made in this eval."
        ),
        "cost_tariff": COST_TARIFF,
        "iterations": [item.as_dict() for item in history],
        "overlays": REGISTRY.snapshot(tenant),
    }
    RESULTS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    baseline, latest = history[0], history[-1]
    type_up = latest.type_accuracy > baseline.type_accuracy
    element_up = latest.element_accuracy > baseline.element_accuracy
    cost_down = latest.total_cost < baseline.total_cost
    print(
        f"type {baseline.type_accuracy:.0%} -> {latest.type_accuracy:.0%}; "
        f"element {baseline.element_accuracy:.0%} -> {latest.element_accuracy:.0%}; "
        f"total cost ${baseline.total_cost:.2f} -> ${latest.total_cost:.2f}; "
        f"wrote {RESULTS_PATH}",
        file=sys.stderr,
    )
    return 0 if type_up and element_up and cost_down else 1


if __name__ == "__main__":
    raise SystemExit(main())

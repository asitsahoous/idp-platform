"""Measure document-type and element accuracy across continual-learning iterations."""

from __future__ import annotations

import json
import sys

from idp_platform.learning.loop import ContinualLearningLoop
from idp_platform.learning.overlays import REGISTRY


def main() -> int:
    tenant = "continual-learning-eval"
    REGISTRY.reset(tenant)
    loop = ContinualLearningLoop.from_corpus(tenant)
    history = loop.run(iterations=2)
    payload = {
        "tenant_id": tenant,
        "train_documents": len(loop.split("train")),
        "heldout_documents": len(loop.split("heldout")),
        "iterations": [item.as_dict() for item in history],
        "overlays": REGISTRY.snapshot(tenant),
    }
    print(json.dumps(payload, indent=2))
    baseline, latest = history[0], history[-1]
    type_up = latest.type_accuracy > baseline.type_accuracy
    element_up = latest.element_accuracy > baseline.element_accuracy
    print(
        f"type {baseline.type_accuracy:.0%} -> {latest.type_accuracy:.0%} "
        f"({'up' if type_up else 'flat/down'}); "
        f"element {baseline.element_accuracy:.0%} -> {latest.element_accuracy:.0%} "
        f"({'up' if element_up else 'flat/down'})",
        file=sys.stderr,
    )
    return 0 if type_up and element_up else 1


if __name__ == "__main__":
    raise SystemExit(main())

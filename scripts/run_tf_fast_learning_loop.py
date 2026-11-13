#!/usr/bin/env python3
"""Run the Trade Finance sample pack through the IDP, then the fast learning loop.

Usage:
    uv run python scripts/run_tf_fast_learning_loop.py \\
        --database-url postgresql://idp:idp@127.0.0.1:5432/idp_acceptance_tf?sslmode=disable \\
        --report .data/tf_fast_loop_report.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run_sample_pack(database_url: str, samples: Path, pack_report: Path) -> dict:
    pack_report.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "run_sample_pack.py"),
        "--samples",
        str(samples),
        "--database-url",
        database_url,
        "--report",
        str(pack_report),
    ]
    completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
    print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, end="", file=sys.stderr)
    return json.loads(pack_report.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=ROOT / "samples" / "trade_finance")
    parser.add_argument("--database-url", help="idp_acceptance_* database; skip the worker pack if omitted")
    parser.add_argument("--skip-sample-pack", action="store_true")
    parser.add_argument("--iterations", type=int, default=2)
    parser.add_argument("--report", type=Path, default=ROOT / ".data" / "tf_fast_loop_report.json")
    args = parser.parse_args()

    from idp_platform.learning.overlays import REGISTRY
    from idp_platform.learning.tf_fast_loop import TradeFinanceFastLoop

    pack_payload = None
    if args.database_url and not args.skip_sample_pack:
        pack_payload = _run_sample_pack(
            args.database_url,
            args.samples,
            args.report.with_name("tf_sample_pack_report.json"),
        )

    tenant = "tf-fast-loop"
    REGISTRY.reset(tenant)
    loop = TradeFinanceFastLoop.from_samples(tenant, args.samples)
    canonical = loop.score(-1, canonical=True).as_dict()
    history = [item.as_dict() for item in loop.run(iterations=args.iterations)]
    payload = {
        "tenant_id": tenant,
        "samples": str(args.samples),
        "train_documents": len(loop.split("train")),
        "heldout_documents": len(loop.split("heldout")),
        "canonical_heldout": canonical,
        "iterations": history,
        "overlays": REGISTRY.snapshot(tenant),
        "cost": {
            "model_calls": 0,
            "estimated_usd": 0.0,
            "note": "Fast loop is regex + marker mining only; no hosted model.",
        },
        "sample_pack": None if pack_payload is None else pack_payload.get("summary"),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    baseline, latest = history[0], history[-1]
    print(
        f"canonical type {canonical['type_accuracy']:.0%} element {canonical['element_accuracy']:.0%}; "
        f"variant type {baseline['type_accuracy']:.0%} -> {latest['type_accuracy']:.0%}; "
        f"element {baseline['element_accuracy']:.0%} -> {latest['element_accuracy']:.0%}",
        file=sys.stderr,
    )
    improved = latest["type_accuracy"] > baseline["type_accuracy"] and latest["element_accuracy"] > baseline["element_accuracy"]
    return 0 if improved else 1


if __name__ == "__main__":
    raise SystemExit(main())

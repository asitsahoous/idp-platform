#!/usr/bin/env python3
"""Exit 0 when the IDP platform build gates pass (static + optional full acceptance).

Use after merge to `main` or before tagging a release:
  uv run python scripts/verify_build_complete.py
  uv run python scripts/verify_build_complete.py --full   # includes PostgreSQL acceptance
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(label: str, cmd: list[str], *, env: dict[str, str] | None = None) -> None:
    print(f"== {label}")
    result = subprocess.run(cmd, cwd=ROOT, env=env)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full",
        action="store_true",
        help="run scripts/run_m0_acceptance.py (requires IDP_ACCEPTANCE_MAINTENANCE_URL or DB)",
    )
    args = parser.parse_args()

    if args.full:
        maintenance = os.environ.get("IDP_ACCEPTANCE_MAINTENANCE_URL")
        if not maintenance and not os.environ.get("IDP_ACCEPTANCE_DATABASE_URL"):
            print(
                "error: --full requires IDP_ACCEPTANCE_MAINTENANCE_URL or IDP_ACCEPTANCE_DATABASE_URL",
                file=sys.stderr,
            )
            return 2

    py = sys.executable
    _run("compileall", [py, "-m", "compileall", "-q", "src", "tests", "scripts"])
    _run("compose stack", [py, str(ROOT / "scripts" / "validate_compose_stack.py")])
    _run("trade finance corpus", [py, str(ROOT / "scripts" / "verify_trade_finance_corpus.py")])
    _run("taxonomy markers", [py, str(ROOT / "scripts" / "verify_taxonomy_markers.py")])
    if args.full:
        _run("m0 acceptance", [py, str(ROOT / "scripts" / "run_m0_acceptance.py")])
    print("BUILD_COMPLETE: all requested gates passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Local graph-build registry used to protect parked threads from version skew."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any


class GraphVersionSkew(RuntimeError):
    """The installed graph build cannot safely resume the pinned thread."""


@dataclass(frozen=True, slots=True)
class GraphBuild:
    graph_version: str
    graph_artifact_digest: str
    langgraph_version: str
    state_schema_version: str


def current_graph_build() -> GraphBuild:
    """Return the only graph build this local runtime is allowed to serve.

    Production will resolve immutable build artifacts from a registry. The local
    implementation deliberately supports one build at a time, which makes an
    unsafe resume fail closed rather than silently running changed graph code.
    """
    runtime_root = Path(__file__).parent
    source_root = runtime_root.parent
    digest_inputs = (
        runtime_root / "graph_registry.py",
        runtime_root / "pipeline.py",
        runtime_root / "worker.py",
        source_root / "api" / "app.py",
        source_root / "cli.py",
        source_root / "contracts" / "base.py",
        source_root / "contracts" / "domain.py",
        source_root / "contracts" / "review.py",
        source_root / "domains" / "registry.py",
        source_root / "domains" / "trade_finance" / "bill_of_lading" / "v1" / "element_contract.json",
        source_root / "domains" / "insurance" / "certificate_of_insurance" / "v1" / "element_contract.json",
        source_root / "providers" / "domain_harness.py",
        source_root / "providers" / "parser_gateway.py",
        source_root / "fixtures" / "trade_finance" / "bill_of_lading.py",
        source_root / "fixtures" / "trade_finance" / "packing_list.py",
        source_root / "fixtures" / "declarative.py",
        source_root / "elements" / "executors.py",
        source_root / "evaluation" / "calibration.py",
        source_root / "evaluation" / "routing.py",
    )
    graph_source = b"".join(
        path.relative_to(source_root).as_posix().encode("utf-8") + b"\0" + path.read_bytes() + b"\0"
        for path in digest_inputs
    )
    return GraphBuild(
        graph_version="m2.6",
        graph_artifact_digest=hashlib.sha256(graph_source).hexdigest(),
        langgraph_version=version("langgraph"),
        state_schema_version="5",
    )


def require_compatible_graph(context: dict[str, Any]) -> GraphBuild:
    build = current_graph_build()
    required = {
        "graph_version": build.graph_version,
        "graph_artifact_digest": build.graph_artifact_digest,
        "langgraph_version": build.langgraph_version,
        "state_schema_version": build.state_schema_version,
    }
    mismatches = {
        key: {"pinned": context.get(key), "installed": expected}
        for key, expected in required.items()
        if context.get(key) != expected
    }
    if mismatches:
        raise GraphVersionSkew(f"Pinned graph build is unavailable: {mismatches}")
    return build

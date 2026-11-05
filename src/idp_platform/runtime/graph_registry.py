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
    graph_source = Path(__file__).with_name("pipeline.py").read_bytes()
    return GraphBuild(
        graph_version="m1.0",
        graph_artifact_digest=hashlib.sha256(graph_source).hexdigest(),
        langgraph_version=version("langgraph"),
        state_schema_version="1",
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

"""Immutable, hash-pinned evaluation run manifests."""
from __future__ import annotations
import hashlib
import json
from typing import Any

def build_evaluation_manifest(*, suite_id: str, fixture_hashes: dict[str, str], configuration_pins: dict[str, str], route: str) -> dict[str, Any]:
    if not suite_id or not route or not fixture_hashes or not configuration_pins:
        raise ValueError("Evaluation manifests require suite, fixture, configuration, and route pins")
    pins = {**fixture_hashes, **configuration_pins}
    if any(not isinstance(k, str) or not k or not isinstance(v, str) or len(v) != 64 for k, v in pins.items()):
        raise ValueError("Evaluation pins must be named SHA-256 digests")
    payload = {"manifest_version": "1", "suite_id": suite_id, "route": route, "fixture_hashes": dict(sorted(fixture_hashes.items())), "configuration_pins": dict(sorted(configuration_pins.items()))}
    payload["manifest_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return payload

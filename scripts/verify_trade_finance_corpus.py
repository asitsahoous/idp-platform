#!/usr/bin/env python3
"""Verify committed Trade Finance corpus manifests and automatic intake routing."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SAMPLES = ROOT / "samples" / "trade_finance"
DEFAULT_MANIFEST = DEFAULT_SAMPLES / "manifest.json"
MIXED = DEFAULT_SAMPLES / "tf_mixed_invoice_packing.json"


def _load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _verify_sample(path: Path, expected_type: str) -> None:
    from idp_platform.providers.parser_gateway import SavedParseArtifactParser
    from idp_platform.contracts.base import ArtifactRef
    from idp_platform.runtime.intake_router import route_automatic_intake

    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    parse_doc = json.loads(raw)
    if isinstance(parse_doc, dict) and parse_doc.get("source_sha256"):
        digest = parse_doc["source_sha256"]
    SavedParseArtifactParser().parse(
        ArtifactRef(
            artifact_id=path.name,
            sha256=digest,
            media_type="application/vnd.idp.parse+json",
            byte_length=len(raw),
        ),
        raw,
    )
    route, _ = route_automatic_intake(media_type="application/vnd.idp.parse+json", content=raw)
    if route.document_type_id != expected_type:
        raise RuntimeError(f"{path.name}: expected {expected_type}, routed {route.document_type_id}")


def _verify_mixed(path: Path) -> None:
    from idp_platform.runtime.intake_router import route_automatic_intake
    from idp_platform.runtime.worker_intake_stages import evaluate_worker_intake_stages

    raw = path.read_bytes()
    doc = json.loads(raw)
    outcome = evaluate_worker_intake_stages(doc, pinned_document_type_id="commercial_invoice")
    if len(outcome.proposed_segments) != 2:
        raise RuntimeError(f"mixed sample expected 2 segments, got {len(outcome.proposed_segments)}")
    types = {segment["document_type_id"] for segment in outcome.proposed_segments}
    if types != {"commercial_invoice", "packing_list"}:
        raise RuntimeError(f"mixed sample segment types {types}")
    route, _ = route_automatic_intake(media_type="application/vnd.idp.parse+json", content=raw)
    if route.execution_plan != "segment_fanout":
        raise RuntimeError(f"mixed sample expected segment_fanout plan, got {route.execution_plan}")


def main() -> int:
    samples_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SAMPLES
    manifest_path = samples_dir / "manifest.json" if (samples_dir / "manifest.json").is_file() else DEFAULT_MANIFEST
    manifest = _load_manifest(manifest_path)
    failures = 0
    for entry in manifest.get("samples", []):
        name = entry["file"]
        expected = entry["document_type_id"]
        path = samples_dir / name
        if not path.is_file():
            print(f"missing: {path}", file=sys.stderr)
            failures += 1
            continue
        raw = path.read_bytes()
        expected_sha = entry.get("source_sha256")
        if isinstance(expected_sha, str) and len(expected_sha) == 64:
            try:
                embedded = json.loads(raw).get("source_sha256")
            except (TypeError, json.JSONDecodeError):
                embedded = None
            if embedded != expected_sha:
                print(f"FAIL {name}: manifest source_sha256 mismatch", file=sys.stderr)
                failures += 1
                continue
        try:
            _verify_sample(path, expected)
        except Exception as exc:
            print(f"FAIL {name}: {exc}", file=sys.stderr)
            failures += 1
    mixed_path = samples_dir / "tf_mixed_invoice_packing.json"
    if not mixed_path.is_file():
        mixed_path = MIXED
    if mixed_path.is_file():
        try:
            _verify_mixed(mixed_path)
        except Exception as exc:
            print(f"FAIL mixed: {exc}", file=sys.stderr)
            failures += 1
    else:
        print("WARN: mixed LC sample not found; skipping segment check", file=sys.stderr)
    if failures:
        print(f"corpus verification failed: {failures} sample(s)", file=sys.stderr)
        return 1
    count = len(manifest.get("samples", []))
    print(f"trade_finance corpus OK ({count} manifest samples + mixed segment check)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

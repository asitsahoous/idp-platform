#!/usr/bin/env python3
"""Run a folder of sample files through the local pipeline and emit a content-free report.

Local only: no hosted model, no network. Uses the public HTTP API in-process with the HS256 test
identity, so every gate (media sniffing, type pinning, fail-closed worker, review states) is the real one.
The JSON report holds counts, hashes (12 hex chars), sizes and outcomes - never file names or content.
A private name map can be written outside the repo with --private-map.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

MEDIA = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".tif": "image/tiff", ".tiff": "image/tiff", ".json": "application/vnd.idp.parse+json"}
DOCUMENT_MEDIA = {"application/pdf", "image/png", "image/jpeg", "image/tiff"}
KEY = "acceptance-test-key-which-is-at-least-32-bytes"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", required=True, type=Path)
    parser.add_argument("--database-url", required=True, help="an idp_acceptance_* database")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--private-map", type=Path)
    parser.add_argument("--max-parses", type=int, default=2, help="bounded Docling attempts on image/PDF files")
    args = parser.parse_args()

    artifacts = tempfile.TemporaryDirectory(prefix="idp-sample-pack-")
    os.environ.update({"IDP_DATABASE_URL": args.database_url, "IDP_ENV": "test", "IDP_OIDC_TEST_MODE": "true",
                       "IDP_OIDC_HS256_TEST_KEY": KEY, "IDP_ARTIFACT_ROOT": artifacts.name})
    from fastapi.testclient import TestClient

    from idp_platform.api.app import app
    from idp_platform.config import Settings, get_settings
    from idp_platform.runtime.packet_stages import MARKERS, classify, page_texts
    from idp_platform.runtime.worker import LocalWorker
    from idp_platform.storage.database import apply_migrations

    get_settings.cache_clear()
    apply_migrations(args.database_url)
    tenant = f"sample-pack-{uuid4().hex[:8]}"

    from idp_platform.auth import mint_local_test_token

    def headers(role: str) -> dict[str, str]:
        roles = ("operator", "reviewer") if role == "operator" else (role,)
        token = mint_local_test_token(key=KEY, issuer="https://local-idp.test", audience="idp-platform",
                                      subject=f"sample-{role}", tenant_id=tenant, roles=roles, consent=(), permissions=())
        return {"Authorization": f"Bearer {token}", "Idempotency-Key": uuid4().hex}

    files = sorted(p for p in args.samples.rglob("*") if p.is_file())
    rows, private, parses_used = [], [], 0
    lane_types = set(MARKERS)
    with TestClient(app) as client:
        settings = Settings(database_url=args.database_url, artifact_root=Path(artifacts.name))
        for index, path in enumerate(files, 1):
            raw = path.read_bytes()
            suffix = path.suffix.lower()
            row = {"id": f"S{index:03d}", "ext": suffix or "(none)", "bytes": len(raw),
                   "sha256_12": hashlib.sha256(raw).hexdigest()[:12]}
            private.append({"id": row["id"], "path": str(path.relative_to(args.samples))})
            media = MEDIA.get(suffix)
            parse_doc = None
            if suffix == ".json":
                try:
                    candidate = json.loads(raw)
                    if isinstance(candidate, dict) and {"pages", "elements", "source_sha256"} <= set(candidate):
                        parse_doc = candidate
                except ValueError:
                    pass
            if media is None or (suffix == ".json" and parse_doc is None):
                # Not an accepted source: prove the intake gate refuses it rather than assuming.
                reply = client.post("/v1/packages", headers=headers("operator"),
                                    files={"file": ("sample" + suffix, raw, "application/octet-stream")},
                                    data={"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"})
                row.update(kind="not_a_document_source", intake_status=reply.status_code, accepted=reply.status_code < 300)
                rows.append(row)
                continue
            if parse_doc is not None:
                texts = page_texts(parse_doc)
                result = classify("\n".join(texts[p] for p in sorted(texts)), tuple(sorted(MARKERS)))
                row.update(kind="canonical_parse_artifact", classification=result.disposition.value,
                           document_type_id=result.document_type_id, pages=len(texts))
                lane = result.document_type_id if result.document_type_id in lane_types else None
                if lane is None:
                    row.update(pipeline="not_submitted", outcome="review_required: no lane classified")
                    rows.append(row)
                    continue
                sector = "insurance" if lane == "certificate_of_insurance" else "trade_finance"
            else:
                row.update(kind="document_image_or_pdf")
                if parses_used >= args.max_parses:
                    row.update(pipeline="not_attempted", outcome="unclassified: parse not attempted (bounded run); never auto-accepted")
                    rows.append(row)
                    continue
                parses_used += 1
                lane, sector = "commercial_invoice", "trade_finance"  # operator-declared type for the bounded attempt
            reply = client.post("/v1/packages", headers=headers("operator"),
                                files={"file": ("sample" + suffix, raw, media)},
                                data={"sector_id": sector, "document_type_id": lane, "type_version": "v1"})
            row["intake_status"] = reply.status_code
            if reply.status_code != 202:
                row.update(pipeline="rejected_at_intake", outcome="review_required: not processed")
                rows.append(row)
                continue
            run_id = reply.json()["run_id"]
            for _ in range(4):
                client.get(f"/v1/playground/runs/{run_id}", headers=headers("reviewer"))
                LocalWorker(settings, owner_id="sample-pack").run_once()
            detail = client.get(f"/v1/playground/runs/{run_id}", headers=headers("reviewer")).json()
            manifest = detail.get("manifest") or {}
            state = manifest.get("acceptance_state")
            row.update(pipeline="worker", declared_type=lane, run_status=detail["run"]["status"], acceptance_state=state,
                       auto_accepted=state == "AUTO_ACCEPTED")
            failure = [e for e in detail["events"] if e["event_type"] == "EXECUTION_FAILED"]
            if failure:
                row["failure_code"] = failure[-1]["payload"].get("error_code")
            rows.append(row)

    summary = {
        "files": len(rows),
        "by_kind": dict(Counter(r["kind"] for r in rows)),
        "by_extension": dict(Counter(r["ext"] for r in rows)),
        "submitted_to_worker": sum(1 for r in rows if r.get("pipeline") == "worker"),
        "auto_accepted": sum(1 for r in rows if r.get("auto_accepted")),
        "intake_accepted_non_documents": sum(1 for r in rows if r["kind"] == "not_a_document_source" and r["accepted"]),
        "parse_attempts_used": parses_used,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    if args.private_map:
        args.private_map.write_text(json.dumps(private, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    artifacts.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

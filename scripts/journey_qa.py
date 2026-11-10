#!/usr/bin/env python3
"""API-backed QA for Drive journey scripts A–E (docs/drive-ux-journey-scripts.md)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

KEY = "acceptance-test-key-which-is-at-least-32-bytes"
BASE = "http://127.0.0.1:8000"


def mint_token(tenant: str) -> str:
    from idp_platform.auth import mint_local_test_token

    return mint_local_test_token(
        key=KEY,
        issuer="https://local-idp.test",
        audience="idp-platform",
        subject="journey-qa",
        tenant_id=tenant,
        roles=("operator", "reviewer", "admin"),
        expires_in_seconds=3600,
    )


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Idempotency-Key": uuid4().hex}


def poll_run(client: httpx.Client, token: str, run_id: str, *, seconds: float = 120.0) -> dict:
    end = time.time() + seconds
    last = {}
    while time.time() < end:
        last = client.get(
            f"/v1/playground/runs/{run_id}",
            headers={"Authorization": f"Bearer {token}"},
        ).json()
        status = last["run"]["status"]
        if status not in {"PENDING", "RUNNING"}:
            return last
        time.sleep(1.0)
    return last


def worker_drain(db_url: str, rounds: int = 40) -> None:
    from idp_platform.config import Settings
    from idp_platform.runtime.worker import LocalWorker

    settings = Settings(database_url=db_url)
    for _ in range(rounds):
        if not LocalWorker(settings, owner_id="journey-qa").run_once():
            break


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--database-url", default="postgresql:///idp")
    parser.add_argument("--base-url", default=BASE)
    parser.add_argument("--worker-rounds", type=int, default=50)
    args = parser.parse_args()
    tenant = f"journey-qa-{uuid4().hex[:8]}"
    token = mint_token(tenant)
    client = httpx.Client(base_url=args.base_url, timeout=120.0)
    auth = lambda: auth_headers(token)
    findings: list[str] = []
    results: dict[str, str] = {}

    def check(journey: str, ok: bool, detail: str) -> None:
        results[journey] = "PASS" if ok else f"FAIL: {detail}"
        if not ok:
            findings.append(f"{journey}: {detail}")

    # Preflight
    r = client.get("/readyz", headers=auth())
    check("preflight", r.status_code == 200, f"readyz {r.status_code}")
    cap = client.get("/v1/playground/capabilities", headers=auth()).json()
    check("dev-token", cap.get("dev_token_enabled") is True, "dev token disabled")

    db = args.database_url
    worker_drain(db, 1)  # load settings only

    # Journey A — quick extract sample
    def quick(sample_id: str) -> dict:
        resp = client.post("/v1/playground/quick-run", json={"sample_id": sample_id}, headers=auth())
        if resp.status_code >= 400:
            raise RuntimeError(f"quick-run {sample_id}: {resp.status_code} {resp.text[:300]}")
        body = resp.json()
        if "run_id" not in body:
            raise RuntimeError(f"quick-run {sample_id} missing run_id: {body}")
        return body

    a = quick("commercial_invoice")
    worker_drain(db, args.worker_rounds)
    ad = poll_run(client, token, a["run_id"])
    check("A-quick-run", ad["run"]["status"] in {"COMPLETED", "WAITING_REVIEW", "PARKED"}, ad["run"]["status"])
    stages = {s["stage"]: s["state"] for s in ad.get("stages", [])}
    check("A-stages", "extract" in stages, "missing extract stage")

    # Journey C — split / mixed_lc
    c = quick("mixed_lc")
    worker_drain(db, args.worker_rounds)
    cd = poll_run(client, token, c["run_id"], seconds=180.0)
    check("C-mixed-lc", cd["run"]["status"] in {"COMPLETED", "WAITING_REVIEW", "PARKED"}, cd["run"]["status"])

    # Journey B — own PDF intake
    pdf = Path("samples/playground_uploads/01_parse_simple_invoice.pdf").read_bytes()
    b = client.post("/v1/intake", files={"file": ("invoice.pdf", pdf, "application/pdf")}, headers=auth()).json()
    worker_drain(db, args.worker_rounds)
    bd = poll_run(client, token, b["run_id"])
    check("B-intake-pdf", bd["run"]["status"] in {"COMPLETED", "WAITING_REVIEW", "PARKED", "FAILED"}, bd["run"]["status"])

    # Journey E — parse lens sample
    e = quick("parse_simple_invoice")
    worker_drain(db, args.worker_rounds)
    ed = poll_run(client, token, e["run_id"])
    check("E-parse-sample", ed["run"]["status"] in {"COMPLETED", "WAITING_REVIEW", "PARKED"}, ed["run"]["status"])
    check("E-pins", isinstance(ed.get("pins"), dict), "pins missing")

    # Journey D — unknown: low-signal JSON parse
    minimal = {
        "artifact_id": "parse-unknown-qa",
        "source_artifact_id": "src-qa",
        "source_sha256": "b" * 64,
        "pages": [{"page_number": 1, "width": 600, "height": 800, "coordinate_system": "image_pixels", "rotation": 0}],
        "elements": [{
            "element_id": "docling-text-1",
            "page": 1,
            "bbox": [1, 1, 500, 100],
            "reading_order": 1,
            "kind": "text_block",
            "text": "miscellaneous note without trade finance markers",
        }],
    }
    import json as _json

    d = client.post(
        "/v1/intake",
        files={"file": ("unk.json", _json.dumps(minimal).encode(), "application/vnd.idp.parse+json")},
        headers=auth(),
    )
    if d.status_code == 422:
        check("D-unknown-intake", True, "routed as intake error (acceptable for ambiguous artifact)")
    else:
        d_body = d.json()
        worker_drain(db, args.worker_rounds)
        dd = poll_run(client, token, d_body["run_id"])
        disposition = (d_body.get("intake") or {}).get("disposition", "")
        check(
            "D-unknown",
            disposition in {"UNKNOWN", "REVIEW_REQUIRED"} or dd["run"]["status"] in {"PARKED", "WAITING_REVIEW"},
            f"disposition={disposition} status={dd['run']['status']}",
        )

    # Studio surfaces (read-only)
    for path, journey in (
        ("/v1/playground/contract", "tabs-contract"),
        ("/v1/playground/runs", "tabs-runs"),
        ("/v1/playground/registry", "types-registry"),
        ("/v1/playground/idp-packages", "packets-list"),
        ("/v1/playground/promotion", "govern-promotion"),
    ):
        resp = client.get(path, headers=auth())
        check(journey, resp.status_code == 200, f"HTTP {resp.status_code}")

    out = {"tenant": tenant, "results": results, "findings": findings}
    print(json.dumps(out, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())

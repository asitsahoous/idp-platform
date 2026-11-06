"""Local operator/developer playground.

The HTML shell and its static assets contain no tenant data. All data is read
through authenticated, read-only ``/v1/playground`` endpoints with the caller's
bearer token, so tenant and role come only from validated claims.
"""
from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from idp_platform.auth import Principal, require_role

_STATIC = Path(__file__).parent / "playground_static"
_READ_ROLES = ("operator", "reviewer", "admin")
# Only these media types are ever served inline; everything else is a download.
_INLINE_TYPES = {"application/pdf", "image/png", "image/jpeg", "image/tiff", "application/json"}
_SHELL_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
        "frame-src blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}

router = APIRouter()


def _principal(request: Request, *roles: str) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise HTTPException(401, "Bearer authentication is required")
    require_role(principal, *roles)
    return principal


def _jsonable(value):
    return json.loads(json.dumps(value, default=str))


_SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>IDP Playground</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="/playground/assets/playground.css"></head>
<body><header><h1>IDP Playground</h1>
<form id="token-form"><label>Bearer token <input id="token" type="password" autocomplete="off" required></label>
<button type="submit">Use token</button><span id="who"></span></form></header>
<nav id="tabs"></nav><main id="view"><p>Enter a bearer token to begin.</p></main>
<script src="/playground/assets/playground.js"></script></body></html>
"""


@router.get("/playground", response_class=HTMLResponse)
def playground_shell() -> HTMLResponse:
    return HTMLResponse(_SHELL, headers=_SHELL_HEADERS)


@router.get("/playground/assets/{name}")
def playground_asset(name: str) -> Response:
    types = {"playground.js": "text/javascript", "playground.css": "text/css"}
    if name not in types:
        raise HTTPException(404, "Not found")
    return Response((_STATIC / name).read_bytes(), media_type=types[name], headers=_SHELL_HEADERS)


@router.get("/v1/playground/runs")
def list_runs(request: Request) -> list[dict]:
    principal = _principal(request, *_READ_ROLES)
    return _jsonable(request.app.state.playground.list_runs(principal.tenant_id))


@router.get("/v1/playground/runs/{run_id}")
def run_detail(request: Request, run_id: UUID) -> JSONResponse:
    from idp_platform.storage.playground_repository import summarize_pins

    principal = _principal(request, *_READ_ROLES)
    state = request.app.state
    run = state.playground.get_run(principal.tenant_id, run_id)
    if run is None:
        raise HTTPException(404, "Package not found")
    context = run.pop("execution_context") or {}
    source = run.pop("source_artifact")
    artifacts = [{"role": "source", "artifact_id": source["artifact_id"], "sha256": source["sha256"],
                  "media_type": source["media_type"], "byte_length": source["byte_length"]}]
    manifest, manifest_ref = None, state.playground.manifest_reference(run_id)
    if manifest_ref:
        artifacts.append({"role": "manifest", **manifest_ref, "media_type": "application/json"})
        try:
            manifest = json.loads(state.artifacts.get_by_digest(manifest_ref["artifact_id"], manifest_ref["sha256"]))
        except (OSError, ValueError):
            # A missing/tampered manifest is reported, never silently ignored.
            manifest = {"error": "manifest artifact is unavailable or failed digest verification"}
    return JSONResponse(_jsonable({
        "run": run,
        "pins": summarize_pins(context),
        "events": state.repository.list_events(principal.tenant_id, run_id) or [],
        "artifacts": artifacts,
        "manifest": manifest,
        "field_occurrences": state.field_reviews.list_occurrences(principal.tenant_id, run_id),
        "packets": state.playground.packet_links(principal.tenant_id, run_id),
    }))


@router.get("/v1/playground/runs/{run_id}/artifacts/{artifact_id:path}")
def run_artifact(request: Request, run_id: UUID, artifact_id: str) -> Response:
    """Serve only artifacts this run references, digest-verified, never as active content."""
    principal = _principal(request, *_READ_ROLES)
    state = request.app.state
    run = state.playground.get_run(principal.tenant_id, run_id)
    if run is None:
        raise HTTPException(404, "Package not found")
    source = run["source_artifact"]
    manifest = state.playground.manifest_reference(run_id)
    if artifact_id == source["artifact_id"]:
        sha256, media_type = source["sha256"], source["media_type"]
    elif manifest and artifact_id == manifest["artifact_id"]:
        sha256, media_type = manifest["sha256"], "application/json"
    else:
        raise HTTPException(404, "Artifact is not part of this run")
    try:
        data = state.artifacts.get_by_digest(artifact_id, sha256)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Artifact content not found") from exc
    except ValueError as exc:
        raise HTTPException(409, "Artifact failed digest verification") from exc
    served = media_type if media_type in _INLINE_TYPES else "application/octet-stream"
    return Response(data, media_type=served, headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Content-Security-Policy": "sandbox", "X-Artifact-SHA256": sha256,
    })


@router.get("/v1/playground/packets")
def list_packets(request: Request) -> list[dict]:
    principal = _principal(request, *_READ_ROLES)
    return _jsonable(request.app.state.playground.list_packets(principal.tenant_id))


@router.get("/v1/playground/evaluations")
def list_evaluations(request: Request) -> list[dict]:
    """Evaluation records are platform-level, so only administrators may read them."""
    _principal(request, "admin")
    return _jsonable(request.app.state.playground.list_evaluations())


@router.get("/v1/playground/promotion")
def promotion_status(request: Request) -> dict:
    _principal(request, *_READ_ROLES)
    return {"status": "NOT_CONFIGURED", "detail": "The governed promotion plane is not implemented yet."}

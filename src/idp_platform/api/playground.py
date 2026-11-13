"""Local operator/developer playground.

The HTML shell and its static assets contain no tenant data. All data is read
through authenticated, read-only ``/v1/playground`` endpoints with the caller's
bearer token, so tenant and role come only from validated claims.
"""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field, model_validator

from idp_platform.auth import Principal, require_role
from idp_platform.contracts.field_review import (
    EvidenceAnnotation, FieldOccurrenceSubmission, FieldReviewAction, FieldReviewSubmission,
    ReasonCode, suggest_reason_code,
)
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound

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
<html lang="en"><head><meta charset="utf-8"><title>Iron Mountain IDP Studio</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="/playground/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/playground/assets/playground.css"></head>
<body><header><div><p class="brand-title">Iron Mountain <span class="brand-accent">InSight DXP</span> · IDP Studio</p>
<p class="sub">Local-first processing · data stays on this machine</p></div>
<form id="token-form"><label>Bearer token <input id="token" type="password" autocomplete="off"></label>
<button type="submit">Use token</button>
<button type="button" id="dev-token" class="hidden">Mint dev token</button><span id="who"></span></form></header>
<nav id="tabs"></nav><main id="view"><p>Enter a bearer token to begin.</p></main>
<script src="/playground/assets/playground.js"></script></body></html>
"""


@router.get("/playground", response_class=HTMLResponse)
def playground_shell() -> HTMLResponse:
    return HTMLResponse(_SHELL, headers=_SHELL_HEADERS)


_FAVICON_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
    b'<rect width="16" height="16" rx="3" fill="#174A7E"/>'
    b'<text x="8" y="12" text-anchor="middle" font-size="10" fill="#fff">I</text></svg>'
)


@router.get("/playground/assets/{name}")
def playground_asset(name: str) -> Response:
    if name == "favicon.svg":
        return Response(_FAVICON_SVG, media_type="image/svg+xml", headers=_SHELL_HEADERS)
    types = {"playground.js": "text/javascript", "playground.css": "text/css"}
    if name not in types:
        raise HTTPException(404, "Not found")
    return Response((_STATIC / name).read_bytes(), media_type=types[name], headers=_SHELL_HEADERS)


@router.get("/favicon.ico", include_in_schema=False)
def playground_favicon() -> Response:
    return Response(_FAVICON_SVG, media_type="image/svg+xml", headers=_SHELL_HEADERS)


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
    parse_ref = state.playground.parse_reference(run_id)
    if parse_ref:
        artifacts.append({"role": "parse", **parse_ref, "media_type": "application/vnd.idp.parse+json"})
    manifest, manifest_ref = None, state.playground.manifest_reference(run_id)
    if manifest_ref:
        artifacts.append({"role": "manifest", **manifest_ref, "media_type": "application/json"})
        try:
            manifest = json.loads(state.artifacts.get_by_digest(manifest_ref["artifact_id"], manifest_ref["sha256"]))
        except (OSError, ValueError):
            # A missing/tampered manifest is reported, never silently ignored.
            manifest = {"error": "manifest artifact is unavailable or failed digest verification"}
    occurrences = state.field_reviews.list_occurrences(principal.tenant_id, run_id)
    stage_records = state.playground.document_stage_summary(principal.tenant_id, run_id)
    extraction = (manifest or {}).get("extraction") if isinstance(manifest, dict) and not manifest.get("error") else None
    missing_evidence = sorted(f for f, r in (extraction or {}).items() if not (r or {}).get("evidence"))
    routing = []
    if isinstance(manifest, dict) and not manifest.get("error"):
        routing = manifest.get("routing_decisions") or []
    events = state.repository.list_events(principal.tenant_id, run_id) or []
    detected_segments: list[dict] = []
    if isinstance(manifest, dict) and not manifest.get("error"):
        detected_segments = list(manifest.get("proposed_segments") or [])
    if not detected_segments:
        for event in events:
            if event.get("event_type") == "WORKER_SEGMENTATION_RECORDED":
                detected_segments = list((event.get("payload") or {}).get("proposed_segments") or [])
    fanout = {}
    if isinstance(manifest, dict) and not manifest.get("error"):
        if manifest.get("acceptance_state") == "SEGMENT_FAN_OUT":
            fanout = {
                "acceptance_state": manifest.get("acceptance_state"),
                "child_run_ids": manifest.get("child_run_ids") or [],
                "packet_id": manifest.get("packet_id"),
            }
    return JSONResponse(_jsonable({
        "run": run,
        "pins": summarize_pins(context),
        "events": events,
        "detected_segments": detected_segments,
        "segment_fanout": fanout or None,
        "artifacts": artifacts,
        "manifest": manifest,
        "routing_decisions": routing,
        "field_occurrences": occurrences,
        "missing_evidence": missing_evidence,
        "stage_records": stage_records,
        "stages": _stage_bar(
            stage_records, manifest_ref, extraction, occurrences, parse_ref, run_status=run.get("status")
        ),
        "packets": state.playground.packet_links(principal.tenant_id, run_id),
        "onboarding_loop": state.playground.onboarding_loop(run_id),
    }))


def _stage_bar(
    stage_records: list[dict],
    manifest_ref: Any,
    extraction: Any,
    occurrences: list[dict],
    parse_ref: Any = None,
    run_status: str | None = None,
) -> list[dict]:
    """Derive stage states only from recorded evidence; anything unrecorded is 'not executed'."""
    def latest(stage: str) -> dict | None:
        rows = [r for r in stage_records if r["stage"] == stage]
        return rows[-1] if rows else None

    classification = latest("CLASSIFICATION")
    segmentation = latest("SEGMENTATION")
    decided = sum(1 for o in occurrences if o["decisions"])
    live = run_status in {"PENDING", "RUNNING"}
    parse_state = "recorded" if (manifest_ref or parse_ref) else ("in progress" if live else "not executed")
    extract_state = "recorded" if extraction is not None else ("in progress" if live else "not executed")
    return [
        {"stage": "intake", "state": "recorded", "detail": "source bound"},
        {"stage": "classify", "state": classification["disposition"] if classification else "not executed",
         "detail": classification["document_type_id"] or classification["reason_code"] if classification else None},
        {"stage": "split", "state": segmentation["disposition"] if segmentation else "not executed",
         "detail": segmentation["reason_code"] if segmentation else None},
        {"stage": "parse", "state": parse_state, "detail": None},
        {"stage": "extract", "state": extract_state, "detail": None},
        {"stage": "review", "state": ("in progress" if decided < len(occurrences) else "complete") if occurrences else "not executed",
         "detail": f"{decided}/{len(occurrences)} fields decided" if occurrences else None},
        {"stage": "manifest", "state": "recorded" if manifest_ref else "not executed", "detail": None},
    ]


_ACCEPTED_UPLOADS = ("application/pdf", "image/png", "image/jpeg", "image/tiff", "application/vnd.idp.parse+json")


@router.get("/v1/playground/capabilities")
def playground_capabilities(request: Request) -> dict[str, bool]:
    settings = request.app.state.settings
    return {
        "dev_token_enabled": bool(
            settings.oidc_test_mode and settings.env in {"local", "test"} and settings.oidc_hs256_test_key
        )
    }


@router.get("/v1/playground/contract")
def upload_contract(request: Request) -> dict:
    """Sectors, types and versions come from the registered domain packs, never from the client."""
    _principal(request, *_READ_ROLES)
    root = Path(__file__).resolve().parent.parent / "domains"
    sectors = []
    for sector in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")):
        types = []
        for doc in sorted(p for p in sector.iterdir() if p.is_dir() and not p.name.startswith("_")):
            versions = sorted(v.name for v in doc.iterdir() if v.is_dir() and not v.name.startswith("_"))
            if versions:
                types.append({"document_type_id": doc.name, "versions": versions})
        if types:
            sectors.append({"sector_id": sector.name, "document_types": types})
    settings = request.app.state.settings
    dev_token = bool(settings.oidc_test_mode and settings.env in {"local", "test"} and settings.oidc_hs256_test_key)
    return {"sectors": sectors, "accepted_media_types": list(_ACCEPTED_UPLOADS),
            "max_upload_bytes": settings.max_upload_bytes,
            "tier": "Local operator playground: your own documents stay on this machine; no credits or hosted models.",
            "dev_token_enabled": dev_token,
            "quick_samples": list(_QUICK_SAMPLES)}


_QUICK_SAMPLES = (
    {"id": "parse_simple_invoice", "label": "Simple invoice PDF", "processor": "parse",
     "path": "samples/playground_uploads/01_parse_simple_invoice.pdf", "media_type": "application/pdf", "mode": "intake"},
    {"id": "parse_multipage_report", "label": "Multipage report PDF", "processor": "parse",
     "path": "samples/playground_uploads/02_parse_multipage_report.pdf", "media_type": "application/pdf", "mode": "intake"},
    {"id": "parse_scanned_style", "label": "Scanned-style PDF", "processor": "parse",
     "path": "samples/playground_uploads/03_parse_scanned_style.pdf", "media_type": "application/pdf", "mode": "intake"},
    {"id": "extract_fields_table", "label": "Fields and table PDF", "processor": "extract",
     "path": "samples/playground_uploads/04_extract_fields_and_table.pdf", "media_type": "application/pdf", "mode": "intake"},
    {"id": "extract_citations", "label": "Citations PDF", "processor": "extract",
     "path": "samples/playground_uploads/05_extract_citations.pdf", "media_type": "application/pdf", "mode": "intake"},
    {"id": "split_lc_packet", "label": "LC packet PDF", "processor": "split",
     "path": "samples/playground_uploads/06_split_lc_packet.pdf", "media_type": "application/pdf", "mode": "intake"},
    {"id": "mixed_lc", "label": "Mixed invoice + packing (fan-out)", "processor": "split",
     "path": "samples/trade_finance/tf_mixed_invoice_packing.json",
     "media_type": "application/vnd.idp.parse+json", "mode": "intake"},
    {"id": "commercial_invoice", "label": "Commercial invoice fixture", "processor": "extract",
     "sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1", "mode": "fixture"},
    {"id": "insurance_coi", "label": "Certificate of insurance fixture", "processor": "extract",
     "sector_id": "insurance", "document_type_id": "certificate_of_insurance", "type_version": "v1", "mode": "fixture"},
)


@router.get("/v1/playground/registry")
def playground_registry(request: Request) -> JSONResponse:
    from idp_platform.api.playground_registry import build_registry_snapshot

    _principal(request, *_READ_ROLES)
    return JSONResponse(_jsonable(build_registry_snapshot(settings=request.app.state.settings)))


@router.get("/v1/playground/registry/{document_type_id}")
def playground_registry_type(request: Request, document_type_id: str) -> JSONResponse:
    from idp_platform.api.playground_registry import registry_type_detail

    _principal(request, *_READ_ROLES)
    detail = registry_type_detail(document_type_id)
    if detail is None:
        raise HTTPException(404, "Unknown document type")
    return JSONResponse(_jsonable(detail))


@router.get("/v1/playground/idp-packages")
def playground_idp_packages(request: Request) -> JSONResponse:
    from idp_platform.packages.idp_package import list_idp_packages

    _principal(request, *_READ_ROLES)
    return JSONResponse(_jsonable({"idp_packages": list_idp_packages()}))


@router.get("/v1/playground/idp-packages/{sector_id}/{package_id}")
def playground_idp_package_detail(
    request: Request, sector_id: str, package_id: str, version: str = "1",
) -> JSONResponse:
    from idp_platform.packages.idp_package import UnknownIdpPackage, resolve_idp_package

    _principal(request, *_READ_ROLES)
    try:
        package, digest = resolve_idp_package(sector_id, package_id, version)
    except UnknownIdpPackage:
        raise HTTPException(404, "Unknown IDP package") from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return JSONResponse(_jsonable({"digest": digest, "package": package}))


@router.get("/v1/playground/rule-catalogs")
def playground_rule_catalogs(request: Request) -> JSONResponse:
    from idp_platform.rules.registry import list_rule_catalogs

    _principal(request, *_READ_ROLES)
    return JSONResponse(_jsonable({"rule_catalogs": list_rule_catalogs()}))


@router.get("/v1/playground/rule-catalogs/{sector_id}/{rulebook_id}")
def playground_rule_catalog_detail(
    request: Request, sector_id: str, rulebook_id: str, version: str = "1",
) -> JSONResponse:
    from idp_platform.rules.registry import UnknownRuleCatalog, resolve_rule_catalog

    _principal(request, *_READ_ROLES)
    try:
        catalog, digest = resolve_rule_catalog(sector_id, rulebook_id, version)
    except UnknownRuleCatalog:
        raise HTTPException(404, "Unknown rule catalog") from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return JSONResponse(_jsonable({"digest": digest, "catalog": catalog}))


@router.post("/v1/playground/dev-token")
def mint_playground_dev_token(request: Request) -> JSONResponse:
    """Mint a short-lived HS256 token when explicit test mode is enabled (local Studio only)."""
    from idp_platform.auth import mint_local_test_token

    settings = request.app.state.settings
    if not (settings.oidc_test_mode and settings.env in {"local", "test"} and settings.oidc_hs256_test_key):
        raise HTTPException(404, "Dev token minting is disabled")
    tenant = (request.headers.get("X-Studio-Tenant") or "studio-tenant").strip()[:120] or "studio-tenant"
    expires = 3600
    token = mint_local_test_token(
        key=settings.oidc_hs256_test_key,
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        subject="studio-dev-user",
        tenant_id=tenant,
        roles=("operator", "reviewer", "admin"),
        consent=(),
        permissions=(),
        expires_in_seconds=expires,
    )
    return JSONResponse({"token": token, "tenant_id": tenant, "expires_in_seconds": expires, "roles": ["operator", "reviewer", "admin"]})


class QuickRunInput(BaseModel):
    model_config = {"extra": "forbid"}
    sample_id: str = Field(min_length=1, max_length=80)


@router.post("/v1/playground/quick-run", status_code=202)
def playground_quick_run(
    request: Request,
    body: QuickRunInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Submit a built-in sample without manual file picking (read-only pack paths on the server)."""
    from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding

    principal = _principal(request, "operator", "reviewer", "admin")
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    sample = next((item for item in _QUICK_SAMPLES if item["id"] == body.sample_id), None)
    if sample is None:
        raise HTTPException(404, "Unknown quick sample")
    root = Path(__file__).resolve().parents[3]
    if sample["mode"] == "intake":
        rel = sample["path"]
        path = root / rel
        content = path.read_bytes()
        media_type = sample["media_type"]
        from idp_platform.api.app import _register_package
        from idp_platform.runtime.intake_router import route_automatic_intake

        try:
            route, _ = route_automatic_intake(
                media_type=media_type, content=content, tenant_id=principal.tenant_id
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return _register_package(
            request,
            tenant=principal.tenant_id,
            content=content,
            media_type=media_type,
            sector_id=route.sector_id,
            document_type_id=route.document_type_id,
            type_version=route.type_version,
            idempotency_key=idempotency_key.strip(),
            intake_meta={
                "mode": "automatic",
                "quick_sample_id": body.sample_id,
                "execution_plan": route.execution_plan,
                "disposition": route.disposition.value,
                "reason_code": route.reason_code,
                "document_type_id": route.document_type_id,
                **(
                    {
                        "anticipated_acceptance_state": "SEGMENT_FAN_OUT",
                        "proposed_segments": [dict(segment) for segment in route.proposed_segments],
                    }
                    if route.execution_plan == "segment_fanout"
                    else {}
                ),
            },
        )
    binding = resolve_domain_binding(sample["sector_id"], sample["document_type_id"], sample["type_version"])
    pack = domain_pack_path(sample["sector_id"], sample["document_type_id"], sample["type_version"])
    content = (pack / binding.fixture_filename).read_bytes()
    from idp_platform.api.app import _register_package

    return _register_package(
        request,
        tenant=principal.tenant_id,
        content=content,
        media_type="application/vnd.idp.parse+json",
        sector_id=sample["sector_id"],
        document_type_id=sample["document_type_id"],
        type_version=sample["type_version"],
        idempotency_key=idempotency_key.strip(),
        intake_meta={"mode": "quick_fixture", "quick_sample_id": body.sample_id},
    )


_CANONICAL_PARSE_TYPES = {"application/json", "application/vnd.idp.parse+json"}


class StageExecutionInput(BaseModel):
    model_config = {"extra": "forbid"}
    candidate_document_types: list[str] | None = Field(default=None, min_length=2, max_length=20)


@router.post("/v1/playground/packets/{packet_id}/documents/{packet_document_id}/stage-execution", status_code=202)
def execute_document_stages(request: Request, packet_id: UUID, packet_document_id: UUID,
                            body: StageExecutionInput | None = None) -> JSONResponse:
    """Governed trigger for the local classifier/splitter.

    Fail-closed: it needs a digest-verified canonical parse artifact; it appends advisory,
    deterministic stage records only. A KNOWN result never accepts anything, and a split is
    only proposed, never applied.
    """
    from idp_platform.runtime.packet_stages import MARKERS, execute_stages, extraction_registered

    principal = _principal(request, *_REVIEW_ROLES)
    state = request.app.state
    document = state.playground.packet_document(principal.tenant_id, packet_id, packet_document_id)
    if document is None:
        raise HTTPException(404, "Packet document not found")
    source = document["source_artifact"]
    if source.get("media_type") in _CANONICAL_PARSE_TYPES:
        reference, bound_to_source = source, False  # the source is itself the saved canonical parse artifact
    else:
        recorded = state.playground.parse_reference(document["run_id"])
        if recorded is None or recorded["source_artifact_sha256"] != source["sha256"]:
            raise HTTPException(409, "No canonical parse artifact has been recorded for this source yet")
        reference, bound_to_source = recorded, True
    try:
        parse_artifact = json.loads(state.artifacts.get_by_digest(reference["artifact_id"], reference["sha256"]))
    except (OSError, ValueError) as exc:
        raise HTTPException(409, "Parse artifact is unavailable or failed digest verification") from exc
    if bound_to_source and (not isinstance(parse_artifact, dict) or parse_artifact.get("source_sha256") != source["sha256"]):
        raise HTTPException(409, "Parse artifact is not bound to this document's source")
    if not isinstance(parse_artifact, dict) or not isinstance(parse_artifact.get("pages"), list):
        raise HTTPException(409, "Parse artifact is not canonical")
    pages = tuple(document["original_pages"])
    if not pages:
        raise HTTPException(409, "The document has no registered original pages")
    candidates = tuple(body.candidate_document_types) if body and body.candidate_document_types else tuple(sorted(MARKERS))
    if len(set(candidates)) != len(candidates) or any(c not in MARKERS for c in candidates):
        raise HTTPException(422, "Candidates must be distinct registered document types")
    try:
        outcome = execute_stages(
            state.packet_repository, tenant_id=principal.tenant_id, packet_id=packet_id,
            packet_document_id=packet_document_id, parse_artifact=parse_artifact, original_pages=pages,
            candidates=candidates)
    except (ValueError, IdempotencyConflict) as exc:
        raise HTTPException(409, str(exc)) from exc
    result = outcome["classification"]
    return JSONResponse(status_code=202, content=_jsonable({
        "classification": {"disposition": result.disposition.value, "document_type_id": result.document_type_id,
                           "candidates": list(result.candidates), "reason_code": result.reason_code,
                           "extraction_supported": extraction_registered(result.document_type_id)},
        "segmentation_confirmed": outcome["segmentation_confirmed"], "proposed_segments": outcome["proposed_segments"],
        "stage_record_ids": [outcome["classification_record"], outcome["segmentation_record"]],
        "acceptance_effect": "none", "runtime_mutation": "none"}))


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
    parse_ref = state.playground.parse_reference(run_id)
    if artifact_id == source["artifact_id"]:
        sha256, media_type = source["sha256"], source["media_type"]
    elif parse_ref and artifact_id == parse_ref["artifact_id"]:
        sha256, media_type = parse_ref["sha256"], "application/vnd.idp.parse+json"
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


@router.get("/v1/playground/runs/{run_id}/pages/{page}/image")
def run_page_image(request: Request, run_id: UUID, page: int) -> Response:
    """Render one page of a PDF source (out-of-process) so reviewers can draw on any page."""
    from idp_platform.providers.pdf_page_renderer import render_pdf_page

    principal = _principal(request, *_READ_ROLES)
    state = request.app.state
    run = state.playground.get_run(principal.tenant_id, run_id)
    if run is None:
        raise HTTPException(404, "Package not found")
    source = run["source_artifact"]
    if source.get("media_type") != "application/pdf":
        raise HTTPException(409, "Page rendering is only available for PDF sources")
    try:
        data = state.artifacts.get_by_digest(source["artifact_id"], source["sha256"])
    except FileNotFoundError as exc:
        raise HTTPException(404, "Artifact content not found") from exc
    except ValueError as exc:
        raise HTTPException(409, "Artifact failed digest verification") from exc
    try:
        rendered = render_pdf_page(data, page)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(rendered.png, media_type="image/png", headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "X-Page-Count": str(rendered.page_count), "X-Page-Width": repr(rendered.width_points),
        "X-Page-Height": repr(rendered.height_points), "X-Source-SHA256": source["sha256"],
        "Access-Control-Expose-Headers": "X-Page-Count, X-Page-Width, X-Page-Height",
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


_REVIEW_ROLES = ("reviewer", "admin")


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


class AnnotationInput(BaseModel):
    model_config = {"extra": "forbid"}
    page: int = Field(strict=True, ge=1)
    page_width: int = Field(strict=True, ge=1)
    page_height: int = Field(strict=True, ge=1)
    bbox: list[float] = Field(min_length=4, max_length=4)
    kind: Literal["ADD", "ADJUST"] = "ADD"
    adjusts_region_index: int | None = Field(default=None, strict=True, ge=0)


class PlaygroundReviewInput(BaseModel):
    model_config = {"extra": "forbid"}
    action: FieldReviewAction
    corrected_value: Any | None = None
    reason_code: ReasonCode
    # The reviewer must confirm the reason; only UNSURE may be submitted unconfirmed.
    reason_confirmed: bool = False
    reason_suggestion: ReasonCode | None = None
    note: str | None = Field(default=None, max_length=1000)
    annotation: AnnotationInput | None = None

    @model_validator(mode="after")
    def check_consistency(self) -> "PlaygroundReviewInput":
        if (self.action is FieldReviewAction.CORRECT) != (self.corrected_value is not None):
            raise ValueError("Only CORRECT decisions carry corrected_value, and CORRECT requires it")
        if not self.reason_confirmed and self.reason_code is not ReasonCode.UNSURE:
            raise ValueError("The reviewer must confirm the reason code or select UNSURE")
        if self.annotation is not None and self.action is FieldReviewAction.ACCEPT:
            raise ValueError("An accepted field cannot carry a new evidence annotation")
        return self


@router.get("/v1/playground/reason-suggestion")
def reason_suggestion(
    request: Request, action: FieldReviewAction, has_annotation: bool = False, value_changed: bool = False,
) -> dict:
    """Suggest a reason for the interaction; the reviewer must still confirm it."""
    _principal(request, *_REVIEW_ROLES)
    suggestion = suggest_reason_code(action, has_annotation=has_annotation, value_changed=value_changed)
    return {"suggested": suggestion.value, "allowed": [code.value for code in ReasonCode], "requires_confirmation": True}


@router.post("/v1/playground/runs/{run_id}/occurrences", status_code=202)
def seed_occurrences(request: Request, run_id: UUID) -> JSONResponse:
    """Register immutable, evidence-grounded occurrences from the run's verified manifest."""
    principal = _principal(request, *_REVIEW_ROLES)
    state = request.app.state
    if state.playground.get_run(principal.tenant_id, run_id) is None:
        raise HTTPException(404, "Package not found")
    reference = state.playground.manifest_reference(run_id)
    if reference is None:
        raise HTTPException(409, "The run has no manifest to review yet")
    try:
        manifest = json.loads(state.artifacts.get_by_digest(reference["artifact_id"], reference["sha256"]))
    except (OSError, ValueError) as exc:
        raise HTTPException(409, "Manifest failed digest verification") from exc
    kinds = {f["field_id"]: f["kind"] for f in (manifest.get("element_contract") or {}).get("fields", [])}
    created, skipped = [], []
    for field_id, result in sorted((manifest.get("extraction") or {}).items()):
        evidence = result.get("evidence") or []
        if not evidence:
            skipped.append({"field_id": field_id, "reason": "no_evidence_regions"})
            continue
        payload = {"field_id": field_id, "value": result.get("normalized_value"), "evidence": evidence,
                   "manifest_sha256": reference["sha256"]}
        outcome = state.field_reviews.register_occurrence(FieldOccurrenceSubmission(
            tenant_id=principal.tenant_id, run_id=run_id, idempotency_key=f"manifest:{run_id}:{field_id}",
            request_digest=_digest(payload), document_id=str(run_id), field_id=field_id,
            element_type=kinds.get(field_id, "Unknown"), original_value=result.get("normalized_value"),
            evidence_regions=evidence,
            provenance={"source": "run_manifest", "manifest_artifact_id": reference["artifact_id"],
                        "manifest_sha256": reference["sha256"]},
        ))
        created.append({"field_id": field_id, "occurrence_id": str(outcome.record_id), "created": outcome.created})
    return JSONResponse(status_code=202, content={"occurrences": created, "skipped": skipped})


@router.post("/v1/playground/occurrences/{occurrence_id}/review", status_code=202)
def review_occurrence(
    request: Request, occurrence_id: UUID, review: PlaygroundReviewInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Append one decision (and optional evidence box); nothing in the runtime changes."""
    principal = _principal(request, *_REVIEW_ROLES)
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    try:
        annotation = EvidenceAnnotation(**{**review.annotation.model_dump(), "bbox": tuple(review.annotation.bbox)}) if review.annotation else None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    note = review.note.strip() if review.note and review.note.strip() else None
    try:
        result = request.app.state.field_reviews.record_decision(FieldReviewSubmission(
            tenant_id=principal.tenant_id, occurrence_id=occurrence_id, idempotency_key=idempotency_key.strip(),
            request_digest=_digest(review.model_dump(mode="json")), action=review.action,
            corrected_value=review.corrected_value, reason_code=review.reason_code.value,
            reviewer_id=principal.subject, decided_at=datetime.now(UTC),
            reason_suggestion=review.reason_suggestion.value if review.reason_suggestion else None,
            reviewer_note=note, annotation=annotation,
        ))
    except PackageNotFound as exc:
        raise HTTPException(404, "Field occurrence not found") from exc
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(status_code=202 if result.created else 200, content={
        "field_decision_id": str(result.record_id), "created": result.created,
        "annotation_recorded": annotation is not None and result.created, "runtime_mutation": "none",
    })


@router.get("/v1/playground/runs/{run_id}/review-context")
def review_context(request: Request, run_id: UUID) -> dict:
    """Short-term, per-run context. It describes this document only and feeds nothing forward."""
    principal = _principal(request, *_READ_ROLES)
    state = request.app.state
    if state.playground.get_run(principal.tenant_id, run_id) is None:
        raise HTTPException(404, "Package not found")
    occurrences = state.field_reviews.list_occurrences(principal.tenant_id, run_id)
    latest = {o["field_id"]: (o["decisions"][-1] if o["decisions"] else None) for o in occurrences}
    return _jsonable({
        "run_id": run_id, "scope": "this_run_only", "influences_future_runs": False,
        "fields_total": len(occurrences),
        "fields_unreviewed": sorted(f for f, d in latest.items() if d is None),
        "latest_outcomes": {f: {"action": d["action"], "reason_code": d["reason_code"]} for f, d in latest.items() if d},
    })


_PROPOSAL_CONSENT = {"TENANT_TRAINING_ALLOWED", "PLATFORM_ELEMENT_TRAINING_ALLOWED"}


@router.post("/v1/playground/patterns/aggregate", status_code=202)
def aggregate_patterns(request: Request) -> dict:
    """Append tenant-scoped pattern snapshots; unchanged evidence creates nothing."""
    principal = _principal(request, *_REVIEW_ROLES)
    return {"snapshots": request.app.state.patterns.aggregate(principal.tenant_id, principal.subject),
            "runtime_mutation": "none"}


@router.get("/v1/playground/patterns")
def list_patterns(request: Request) -> list[dict]:
    principal = _principal(request, *_REVIEW_ROLES)
    return _jsonable(request.app.state.patterns.list_snapshots(principal.tenant_id))


@router.post("/v1/playground/patterns/{snapshot_id}/proposals", status_code=202)
def propose_from_pattern(
    request: Request, snapshot_id: UUID, idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Create an inert, reviewable draft. It cannot edit any prompt, skill, cell, rule, route, or model."""
    from idp_platform.storage.pattern_repository import ProposalIneligible

    principal = _principal(request, "admin")
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    consent = sorted(principal.consent & _PROPOSAL_CONSENT)
    if len(consent) != 1 or "candidate_generation" not in principal.permissions:
        raise HTTPException(403, "Proposals need training consent and candidate_generation permission in the token")
    try:
        result = request.app.state.patterns.propose(
            principal.tenant_id, snapshot_id, idempotency_key=idempotency_key.strip(),
            proposed_by=principal.subject, consent_state=consent[0])
    except PackageNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except ProposalIneligible as exc:
        raise HTTPException(422, str(exc)) from exc
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(status_code=202 if result.created else 200, content={
        "proposal_id": str(result.proposal_id), "created": result.created, "status": "DRAFT",
        "learning_action": "draft_only", "runtime_mutation": "none"})


@router.get("/v1/playground/pattern-proposals")
def list_pattern_proposals(request: Request) -> list[dict]:
    principal = _principal(request, *_REVIEW_ROLES)
    return _jsonable(request.app.state.patterns.list_proposals(principal.tenant_id))


@router.get("/v1/playground/improvement-ledger")
def improvement_ledger(request: Request, limit: int = 50) -> list[dict]:
    principal = _principal(request, "admin")
    return _jsonable(request.app.state.ledger.list_entries(principal.tenant_id, limit))


@router.get("/v1/playground/onboarding-proposals")
def list_onboarding_proposals(request: Request, limit: int = 50) -> JSONResponse:
    """Non-Identified IDP stack: reviewable type proposals. They never register a document type."""
    principal = _principal(request, *_READ_ROLES)
    return JSONResponse(_jsonable(request.app.state.playground.list_onboarding_proposals(principal.tenant_id, min(max(limit, 1), 100))))


class OnboardingFieldInput(BaseModel):
    model_config = {"extra": "forbid"}
    field_id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=500)
    value_type: Literal["string", "number", "date"] = "string"
    sample_value: str | None = Field(default=None, max_length=500)
    evidence_quote: str | None = Field(default=None, max_length=500)


class OnboardingDecisionInput(BaseModel):
    model_config = {"extra": "forbid"}
    action: Literal["approve", "reject"]
    type_id: str | None = Field(default=None, min_length=1, max_length=80)
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    sector_id: str = Field(default="general", min_length=1, max_length=80)
    markers: list[str] | None = None
    fields: list[OnboardingFieldInput] | None = None


@router.post("/v1/playground/runs/{run_id}/onboarding/decision")
def decide_onboarding(request: Request, run_id: UUID, body: OnboardingDecisionInput) -> JSONResponse:
    principal = _principal(request, *_REVIEW_ROLES)
    from idp_platform.onboarding.service import decide_onboarding as apply_decision

    fields = None
    if body.fields is not None:
        fields = [
            {
                "field_id": item.field_id,
                "label": item.label,
                "definition": item.definition,
                "value_type": item.value_type,
                "value": item.sample_value or "",
                "evidence_quote": item.evidence_quote or "",
            }
            for item in body.fields
        ]
    try:
        result = apply_decision(
            request.app.state.pool,
            tenant_id=principal.tenant_id,
            run_id=run_id,
            principal_subject=principal.subject,
            action=body.action,
            type_id=body.type_id,
            display_name=body.display_name,
            sector_id=body.sector_id,
            markers=body.markers,
            fields=fields,
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return JSONResponse(result)


@router.get("/v1/playground/tenant-document-types")
def list_tenant_document_types(request: Request) -> JSONResponse:
    principal = _principal(request, *_READ_ROLES)
    from idp_platform.storage.tenant_type_repository import TenantTypeRepository

    rows = TenantTypeRepository(request.app.state.pool).list_types(principal.tenant_id)
    return JSONResponse(_jsonable(rows))


@router.get("/v1/playground/promotion")
def promotion_status(request: Request) -> dict:
    principal = _principal(request, *_READ_ROLES)
    releases = request.app.state.releases
    by_state: dict[str, int] = {}
    for release in releases.list(principal.tenant_id):
        by_state[release["state"]] = by_state.get(release["state"], 0) + 1
    return {**releases.freeze_status(principal.tenant_id), "releases_by_state": by_state}

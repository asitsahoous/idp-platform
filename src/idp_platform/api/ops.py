"""Operations API (M5.6): metrics, retention policies, audit export, recovery report."""
from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

from idp_platform.auth import Principal, require_role
from idp_platform.observability import METRICS

router = APIRouter()


def _principal(request: Request, *roles: str) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise HTTPException(401, "Bearer authentication is required")
    require_role(principal, *roles)
    return principal


class RetentionInput(BaseModel):
    model_config = {"extra": "forbid"}
    record_class: Literal["ARTIFACTS", "AUDIT", "EVIDENCE", "ROUTING", "RUN_EVENTS"]
    retention_days: int = Field(ge=1, le=3650)
    legal_hold: bool = False
    reason: str = Field(min_length=1, max_length=1000)


@router.get("/metrics", response_class=PlainTextResponse)
def metrics() -> PlainTextResponse:
    """Unauthenticated by convention for scrapers; carries no tenant, run or document data."""
    return PlainTextResponse(METRICS.render(), media_type="text/plain; version=0.0.4")


@router.post("/v1/retention-policies", status_code=202)
def set_retention(request: Request, body: RetentionInput) -> dict[str, Any]:
    principal = _principal(request, "admin")
    return request.app.state.ops.set_retention(
        principal.tenant_id, record_class=body.record_class, retention_days=body.retention_days,
        legal_hold=body.legal_hold, set_by=principal.subject, reason=body.reason)


@router.get("/v1/retention-policies")
def get_retention(request: Request) -> dict[str, Any]:
    principal = _principal(request, "reviewer", "admin")
    ops = request.app.state.ops
    return json.loads(json.dumps(
        {"policies": ops.effective_retention(principal.tenant_id), "report": ops.retention_report(principal.tenant_id)},
        default=str))


@router.get("/v1/audit/export")
def audit_export(request: Request) -> Response:
    principal = _principal(request, "admin")
    lines = request.app.state.ops.audit_export(principal.tenant_id)
    return Response("\n".join(lines) + "\n", media_type="application/x-ndjson")


@router.get("/v1/ops/recovery")
def recovery(request: Request) -> dict[str, Any]:
    principal = _principal(request, "admin")
    return json.loads(json.dumps(request.app.state.ops.recovery_report(principal.tenant_id), default=str))

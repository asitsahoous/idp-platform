"""Governed promotion API (M5.4). Every mutation needs an authenticated administrator."""
from __future__ import annotations

import json
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from idp_platform.auth import Principal, require_role
from idp_platform.storage.execution_repository import IdempotencyConflict, PackageNotFound
from idp_platform.storage.release_repository import ReleaseGateDenied

router = APIRouter(prefix="/v1")


def _admin(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise HTTPException(401, "Bearer authentication is required")
    require_role(principal, "admin")
    return principal


def _reader(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise HTTPException(401, "Bearer authentication is required")
    require_role(principal, "reviewer", "admin")
    return principal


def _plain(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _key(value: str) -> str:
    if not value.strip() or len(value) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    return value.strip()


def _guard(call):
    try:
        return call()
    except PackageNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except ReleaseGateDenied as exc:
        raise HTTPException(409, str(exc)) from exc
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc


class ReleaseInput(BaseModel):
    model_config = {"extra": "forbid"}
    candidate_kind: Literal["PATTERN_PROPOSAL", "LEARNING_CANDIDATE"]
    candidate_id: UUID
    training_dataset_id: UUID
    heldout_dataset_id: UUID
    runtime_config: dict[str, Any] = Field(min_length=1)
    model_backed: bool = False


class EvaluationInput(BaseModel):
    model_config = {"extra": "forbid"}
    evaluation_id: UUID
    calibration_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class ApprovalInput(BaseModel):
    model_config = {"extra": "forbid"}
    rationale: str = Field(min_length=1, max_length=1000)


class TransitionInput(BaseModel):
    model_config = {"extra": "forbid"}
    to_state: Literal["SHADOW", "CANARY", "ACTIVE", "ROLLED_BACK", "DEMOTED"]
    reason: str = Field(min_length=1, max_length=1000)


class FreezeInput(BaseModel):
    model_config = {"extra": "forbid"}
    action: Literal["FREEZE", "UNFREEZE"]
    reason: str = Field(min_length=1, max_length=1000)


class CalibrationSample(BaseModel):
    model_config = {"extra": "forbid"}
    confidence: float = Field(ge=0, le=1)
    correct: bool


class CalibrationInput(BaseModel):
    model_config = {"extra": "forbid"}
    model_reference: str = Field(min_length=1, max_length=200)
    samples: list[CalibrationSample] = Field(min_length=1, max_length=20000)


@router.post("/calibrations", status_code=202)
def record_calibration(request: Request, body: CalibrationInput) -> dict:
    """The server computes ECE and the digest; callers cannot assert a calibration outcome."""
    principal = _admin(request)
    return _guard(lambda: request.app.state.releases.record_calibration(
        principal.tenant_id, model_reference=body.model_reference,
        samples=[(s.confidence, s.correct) for s in body.samples], actor=principal.subject))


@router.post("/releases", status_code=202)
def create_release(request: Request, body: ReleaseInput,
                   idempotency_key: Annotated[str, Header(alias="Idempotency-Key")]) -> JSONResponse:
    principal = _admin(request)
    release_id, created = _guard(lambda: request.app.state.releases.create(
        principal.tenant_id, idempotency_key=_key(idempotency_key), candidate_kind=body.candidate_kind,
        candidate_id=body.candidate_id, training_dataset_id=body.training_dataset_id,
        heldout_dataset_id=body.heldout_dataset_id, runtime_config=body.runtime_config,
        model_backed=body.model_backed, created_by=principal.subject))
    return JSONResponse(status_code=202 if created else 200, content={
        "release_id": str(release_id), "created": created, "state": "DRAFT", "runtime_mutation": "none"})


@router.get("/releases")
def list_releases(request: Request) -> list[dict]:
    return _plain(request.app.state.releases.list(_reader(request).tenant_id))


@router.get("/releases/{release_id}")
def get_release(request: Request, release_id: UUID) -> dict:
    detail = request.app.state.releases.get(_reader(request).tenant_id, release_id)
    if detail is None:
        raise HTTPException(404, "Release not found")
    return _plain(detail)


@router.post("/releases/{release_id}/evaluations", status_code=202)
def record_evaluation(request: Request, release_id: UUID, body: EvaluationInput) -> dict:
    principal = _admin(request)
    return _guard(lambda: request.app.state.releases.record_evaluation(
        principal.tenant_id, release_id, body.evaluation_id, calibration_digest=body.calibration_digest,
        actor=principal.subject))


@router.post("/releases/{release_id}/approval", status_code=202)
def approve_release(request: Request, release_id: UUID, body: ApprovalInput) -> dict:
    principal = _admin(request)
    return _guard(lambda: request.app.state.releases.approve(
        principal.tenant_id, release_id, approver_id=principal.subject, rationale=body.rationale))


@router.post("/releases/{release_id}/transitions", status_code=202)
def transition_release(request: Request, release_id: UUID, body: TransitionInput) -> dict:
    principal = _admin(request)
    return _guard(lambda: request.app.state.releases.transition(
        principal.tenant_id, release_id, body.to_state, actor=principal.subject, reason=body.reason))


@router.post("/learning-freeze", status_code=202)
def set_learning_freeze(request: Request, body: FreezeInput) -> dict:
    principal = _admin(request)
    return request.app.state.releases.set_freeze(
        principal.tenant_id, action=body.action, actor=principal.subject, reason=body.reason)


@router.get("/learning-freeze")
def get_learning_freeze(request: Request) -> dict:
    return request.app.state.releases.freeze_status(_reader(request).tenant_id)


class RouteInput(BaseModel):
    model_config = {"extra": "forbid"}
    subject_key: str = Field(min_length=1, max_length=200)


class TripwireInput(BaseModel):
    model_config = {"extra": "forbid"}
    reason_code: Literal["CUSTODY_FAILURE", "PROVENANCE_FAILURE", "INVALID_PIN", "CRITICAL_ESCAPE",
                         "IMMUTABLE_RULE_VIOLATION", "SAFETY_REGRESSION", "OPERATIONAL_DEGRADATION"]
    detail: dict[str, Any] = Field(default_factory=dict)


@router.post("/releases/{release_id}/route", status_code=202)
def route_decision(request: Request, release_id: UUID, body: RouteInput) -> dict:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise HTTPException(401, "Bearer authentication is required")
    require_role(principal, "operator", "reviewer", "admin")
    return _guard(lambda: request.app.state.releases.decide(
        principal.tenant_id, release_id, body.subject_key, actor=principal.subject))


@router.post("/releases/{release_id}/tripwires", status_code=202)
def raise_tripwire(request: Request, release_id: UUID, body: TripwireInput) -> dict:
    principal = _admin(request)
    return _guard(lambda: request.app.state.releases.trip(
        principal.tenant_id, release_id, body.reason_code, actor=principal.subject, detail=body.detail))


@router.get("/releases/{release_id}/monitoring")
def release_monitoring(request: Request, release_id: UUID) -> dict:
    return _plain(_guard(lambda: request.app.state.releases.monitoring(_reader(request).tenant_id, release_id)))

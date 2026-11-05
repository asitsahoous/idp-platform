"""Local HTTP API for package intake and execution inspection."""

from __future__ import annotations

import hashlib
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from idp_platform.config import get_settings
from idp_platform.contracts.base import ExecutionContext
from idp_platform.contracts.learning import (
    AdjudicationStatus,
    ConsentState,
    LabelReasonCode,
    LabelValueKind,
    LearningEvidenceKind,
    LearningEvidenceSubmission,
)
from idp_platform.contracts.review import ReviewAction, ReviewDecisionSubmission
from idp_platform.domains.registry import (
    UnknownTypeSnapshot, resolve_domain_binding, resolve_retry_policy, resolve_type_snapshot,
)
from idp_platform.runtime.graph_registry import current_graph_build
from idp_platform.storage.artifact_store import LocalFilesystemArtifactStore
from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.execution_repository import (
    ExecutionRepository,
    IdempotencyConflict,
    PackageSubmission,
    PackageNotFound,
    ReviewCaseUnavailable,
)

logger = logging.getLogger("idp_platform.api")


class LearningEvidenceInput(BaseModel):
    """Final correction-event shape captured now, before the M4 review UI."""

    event_kind: LearningEvidenceKind
    document_id: str = Field(min_length=1, max_length=200)
    field_id: str | None = Field(default=None, max_length=200)
    element_type: str | None = Field(default=None, max_length=100)
    layout_family: str | None = Field(default=None, max_length=200)
    source_family: str | None = Field(default=None, max_length=200)
    original_value: Any = None
    corrected_value: Any = None
    value_kind: LabelValueKind
    reason_code: LabelReasonCode
    exception_trigger: str = Field(min_length=1, max_length=200)
    source_page: int | None = Field(default=None, ge=1)
    evidence_regions: list[dict[str, Any]] = Field(default_factory=list)
    crop_artifact: dict[str, Any] | None = None
    reviewer_id: str = Field(min_length=1, max_length=200)
    reviewed_at: datetime
    adjudication_status: AdjudicationStatus = AdjudicationStatus.PENDING
    consent_state: ConsentState
    permission_scope: dict[str, Any]
    provenance: dict[str, Any]

    @model_validator(mode="after")
    def validate_blind_audit_shape(self) -> "LearningEvidenceInput":
        if self.event_kind == LearningEvidenceKind.BLIND_AUDIT and self.exception_trigger != "blind_audit":
            raise ValueError("BLIND_AUDIT evidence must use exception_trigger=blind_audit")
        return self


class ReviewDecisionInput(BaseModel):
    """M1 resume contract; field-level decisions extend this in the M4 review UI."""

    decision_id: UUID
    action: ReviewAction
    reviewer_id: str = Field(min_length=1, max_length=200)
    decided_at: datetime
    rationale_code: str | None = Field(default=None, max_length=200)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    apply_migrations(settings.database_url)
    pool = create_pool(settings.database_url)
    app.state.settings = settings
    app.state.pool = pool
    app.state.repository = ExecutionRepository(pool)
    app.state.artifacts = LocalFilesystemArtifactStore(settings.artifact_root)
    try:
        yield
    finally:
        pool.close()


app = FastAPI(
    title="IDP Platform Local API",
    version="0.1.0",
    description="Sector-neutral document package intake API (local development).",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_correlation(request: Request, call_next):
    """Attach a bounded correlation ID without trusting arbitrary headers."""
    supplied = request.headers.get("X-Request-ID", "").strip()
    request_id = supplied if 1 <= len(supplied) <= 128 else str(uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


def _tenant(tenant_id: str) -> str:
    value = tenant_id.strip()
    if not value or len(value) > 120:
        raise HTTPException(400, "X-Tenant-ID must contain 1–120 characters")
    return value


@app.get("/healthz")
def liveness(request: Request) -> dict[str, str]:
    """Process liveness probe; it intentionally does not require dependencies."""
    return {"status": "ok", "environment": request.app.state.settings.env}


@app.get("/readyz")
def readiness(request: Request) -> dict[str, str]:
    """Dependency readiness probe for local process supervision."""
    try:
        with request.app.state.pool.connection() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception as exc:
        logger.exception("Database health check failed")
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ok", "database": "ok", "environment": request.app.state.settings.env}


@app.get("/health")
def health(request: Request) -> dict[str, str]:
    """Backward-compatible alias for the dependency readiness probe."""
    return readiness(request)


@app.post("/v1/packages", status_code=202)
def submit_package(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    tenant_id: Annotated[str, Header(alias="X-Tenant-ID")] = "local-dev",
    sector_id: Annotated[str, Form()] = "trade_finance",
    document_type_id: Annotated[str, Form()] = "bill_of_lading",
    type_version: Annotated[str, Form()] = "v1",
) -> JSONResponse:
    tenant = _tenant(tenant_id)
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    settings = request.app.state.settings
    try:
        snapshot = resolve_type_snapshot(sector_id, document_type_id, type_version)
        binding = resolve_domain_binding(sector_id, document_type_id, type_version)
        retry_policy = resolve_retry_policy(binding)
        element_contract = binding.element_contract
    except UnknownTypeSnapshot as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    content = file.file.read(settings.max_upload_bytes + 1)
    if not content:
        raise HTTPException(400, "Uploaded file is empty")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, f"Upload exceeds {settings.max_upload_bytes} bytes")
    media_type = file.content_type or "application/octet-stream"
    digest = hashlib.sha256(content).hexdigest()
    artifact = request.app.state.artifacts.put(f"sha256/{digest}", content, media_type)
    artifact_dict = asdict(artifact)
    request_data = {
        "tenant_id": tenant,
        "source_sha256": digest,
        "media_type": media_type,
        "sector_id": sector_id,
        "document_type_id": document_type_id,
        "type_version": type_version,
        "type_digest": snapshot.digest,
    }
    request_digest = hashlib.sha256(
        json.dumps(request_data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    graph_build = current_graph_build()
    submission = PackageSubmission(
        tenant_id=tenant,
        idempotency_key=idempotency_key.strip(),
        request_digest=request_digest,
        source_artifact=artifact_dict,
        sector_id=snapshot.sector_id,
        document_type_id=snapshot.document_type_id,
        type_version=snapshot.version,
        type_digest=snapshot.digest,
        execution_context=asdict(ExecutionContext(
            context_id=str(uuid4()),
            graph_version=graph_build.graph_version,
            graph_artifact_digest=graph_build.graph_artifact_digest,
            langgraph_version=graph_build.langgraph_version,
            state_schema_version=graph_build.state_schema_version,
            type_snapshot=snapshot,
            rules_version=binding.rules_version,
            model_registry_version=binding.model_registry_version,
            prompt_builder_version=binding.prompt_builder_version,
            retry_policy=retry_policy,
            element_contract=element_contract,
        )),
        graph_version=graph_build.graph_version,
        state_schema_version=graph_build.state_schema_version,
    )
    try:
        result = request.app.state.repository.submit_package(submission)
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(
        status_code=202 if result.created else 200,
        content={
            "run_id": str(result.run_id),
            "status": result.status,
            "created": result.created,
            "source_sha256": artifact.sha256,
            "type_snapshot": {
                "sector_id": snapshot.sector_id,
                "document_type_id": snapshot.document_type_id,
                "version": snapshot.version,
                "digest": snapshot.digest,
            },
        },
    )


@app.get("/v1/packages/{run_id}")
def get_package(
    request: Request,
    run_id: UUID,
    tenant_id: Annotated[str, Header(alias="X-Tenant-ID")] = "local-dev",
) -> dict:
    row = request.app.state.repository.get_package(_tenant(tenant_id), run_id)
    if row is None:
        raise HTTPException(404, "Package not found")
    return {key: (str(value) if isinstance(value, UUID) else value) for key, value in row.items()}


@app.get("/v1/packages/{run_id}/events")
def get_events(
    request: Request,
    run_id: UUID,
    tenant_id: Annotated[str, Header(alias="X-Tenant-ID")] = "local-dev",
) -> list[dict]:
    rows = request.app.state.repository.list_events(_tenant(tenant_id), run_id)
    if rows is None:
        raise HTTPException(404, "Package not found")
    return rows


@app.post("/v1/packages/{run_id}/learning-evidence", status_code=202)
def capture_learning_evidence(
    request: Request,
    run_id: UUID,
    evidence: LearningEvidenceInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    tenant_id: Annotated[str, Header(alias="X-Tenant-ID")] = "local-dev",
) -> JSONResponse:
    """Store a correction, adjudication, or blind audit in its final raw format.

    This endpoint intentionally has no side effect on runtime prompts, rules,
    routing, candidate generation, or model training.
    """
    tenant = _tenant(tenant_id)
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    payload = evidence.model_dump(mode="json")
    request_digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    try:
        result = request.app.state.repository.capture_learning_evidence(
            LearningEvidenceSubmission(
                tenant_id=tenant,
                run_id=run_id,
                idempotency_key=idempotency_key.strip(),
                request_digest=request_digest,
                event_kind=evidence.event_kind,
                document_id=evidence.document_id,
                field_id=evidence.field_id,
                element_type=evidence.element_type,
                layout_family=evidence.layout_family,
                source_family=evidence.source_family,
                original_value=evidence.original_value,
                corrected_value=evidence.corrected_value,
                value_kind=evidence.value_kind,
                reason_code=evidence.reason_code,
                exception_trigger=evidence.exception_trigger,
                source_page=evidence.source_page,
                evidence_regions=evidence.evidence_regions,
                crop_artifact=evidence.crop_artifact,
                reviewer_id=evidence.reviewer_id,
                reviewed_at=evidence.reviewed_at.isoformat(),
                adjudication_status=evidence.adjudication_status,
                consent_state=evidence.consent_state,
                permission_scope=evidence.permission_scope,
                provenance=evidence.provenance,
            )
        )
    except PackageNotFound as exc:
        raise HTTPException(404, "Package not found") from exc
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(
        status_code=202 if result.created else 200,
        content={
            "evidence_id": str(result.evidence_id),
            "created": result.created,
            "learning_action": "captured_only",
        },
    )


@app.post("/v1/packages/{run_id}/review-decision", status_code=202)
def submit_review_decision(
    request: Request,
    run_id: UUID,
    decision: ReviewDecisionInput,
    tenant_id: Annotated[str, Header(alias="X-Tenant-ID")] = "local-dev",
) -> JSONResponse:
    """Persist a decision, then enqueue a same-thread graph resume.

    The decision endpoint never invokes LangGraph itself. That separation keeps
    the decision durable even if a worker is unavailable at submission time.
    """
    tenant = _tenant(tenant_id)
    payload = decision.model_dump(mode="json")
    request_digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    try:
        result = request.app.state.repository.record_review_decision(
            ReviewDecisionSubmission(
                tenant_id=tenant,
                run_id=run_id,
                decision_id=decision.decision_id,
                request_digest=request_digest,
                action=decision.action,
                reviewer_id=decision.reviewer_id,
                decided_at=decision.decided_at.isoformat(),
                rationale_code=decision.rationale_code,
            )
        )
    except PackageNotFound as exc:
        raise HTTPException(404, "Open review case not found") from exc
    except (IdempotencyConflict, ReviewCaseUnavailable) as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(
        status_code=202 if result.created else 200,
        content={
            "review_case_id": str(result.review_case_id),
            "decision_id": str(result.decision_id),
            "created": result.created,
            "resume": "queued",
        },
    )

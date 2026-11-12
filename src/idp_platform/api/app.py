"""Local HTTP API for package intake and execution inspection."""

from __future__ import annotations

import hashlib
import html
import json
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, model_validator

from idp_platform.auth import Principal, principal_from_request, require_role
from idp_platform.config import get_settings
from idp_platform.contracts.base import ArtifactRef, ExecutionContext
from idp_platform.contracts.packet import (DocumentStage, DocumentStageSubmission, PacketSubmission, StageDisposition)
from idp_platform.contracts.learning import (
    AdjudicationStatus,
    CandidateKind,
    CandidateSubmission,
    ConsentState,
    LabelReasonCode,
    LabelValueKind,
    LearningEvidenceKind,
    LearningEvidenceSubmission,
)
from idp_platform.contracts.review import ReviewAction, ReviewDecisionSubmission
from idp_platform.contracts.field_review import (
    FieldAdjudicationStatus, FieldAdjudicationSubmission, FieldOccurrenceSubmission,
    FieldReviewAction, FieldReviewSubmission,
)
from idp_platform.contracts.datasets import DatasetSubmission, LabelSubmission
from idp_platform.domains.registry import (
    UnknownElementSnapshot,
    UnknownTypeSnapshot,
    resolve_domain_binding,
    resolve_element_snapshot_refs,
    resolve_packet_manifest,
    resolve_retry_policy,
    resolve_routing_profile,
    resolve_type_snapshot,
)
from idp_platform.runtime.graph_registry import current_graph_build
from idp_platform.runtime.intake_router import AutomaticIntakeRoute, IntakeRoutingError, route_automatic_intake
from idp_platform.storage.artifact_store import LocalFilesystemArtifactStore
from idp_platform.storage.database import apply_migrations, create_pool
from idp_platform.storage.execution_repository import (
    CandidateIneligible,
    ExecutionRepository,
    IdempotencyConflict,
    PackageSubmission,
    PackageNotFound,
    ReviewCaseUnavailable,
)

from idp_platform.storage.packet_repository import PacketRepository
from idp_platform.storage.field_review_repository import FieldReviewRepository
from idp_platform.storage.dataset_repository import DatasetRepository
from idp_platform.storage.playground_repository import PlaygroundRepository
from idp_platform.storage.pattern_repository import PatternMemoryRepository
from idp_platform.storage.release_repository import ReleaseRepository
from idp_platform.api.promotion import router as promotion_router
from idp_platform.api.ops import router as ops_router
from idp_platform.observability import ObservabilityMiddleware, configure_logging
from idp_platform.storage.ops_repository import OpsRepository
from idp_platform.api.playground import router as playground_router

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
    reviewed_at: datetime
    adjudication_status: AdjudicationStatus = AdjudicationStatus.PENDING
    provenance: dict[str, Any]

    @model_validator(mode="after")
    def validate_blind_audit_shape(self) -> "LearningEvidenceInput":
        if self.event_kind == LearningEvidenceKind.BLIND_AUDIT and self.exception_trigger != "blind_audit":
            raise ValueError("BLIND_AUDIT evidence must use exception_trigger=blind_audit")
        return self


class LearningCandidateInput(BaseModel):
    """Immutable draft proposal; it is never an active runtime configuration."""

    evidence_id: UUID
    candidate_kind: CandidateKind
    element_kind: str = Field(min_length=1, max_length=100)
    document_type_id: str | None = Field(default=None, min_length=1, max_length=80)
    proposal: dict[str, Any] = Field(min_length=1)
    provenance: dict[str, Any] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_scope(self) -> "LearningCandidateInput":
        if self.candidate_kind is CandidateKind.ELEMENT_SKILL and self.document_type_id is not None:
            raise ValueError("ELEMENT_SKILL candidates must not name a document type")
        if self.candidate_kind is CandidateKind.TYPE_ELEMENT_CELL and self.document_type_id is None:
            raise ValueError("TYPE_ELEMENT_CELL candidates require a document type")
        if self.candidate_kind is CandidateKind.DOCUMENT_TYPE:
            if self.document_type_id is None:
                raise ValueError("DOCUMENT_TYPE candidates require a proposed document_type_id")
            if self.element_kind != "taxonomy":
                raise ValueError("DOCUMENT_TYPE candidates must use element_kind=taxonomy")
        return self


class ReviewDecisionInput(BaseModel):
    """M1 resume contract; field-level decisions extend this in the M4 review UI."""

    decision_id: UUID
    action: ReviewAction
    decided_at: datetime
    rationale_code: str | None = Field(default=None, max_length=200)


class FieldOccurrenceInput(BaseModel):
    model_config = {"extra": "forbid"}
    document_id: str = Field(min_length=1, max_length=200)
    field_id: str = Field(min_length=1, max_length=200)
    element_type: str = Field(min_length=1, max_length=100)
    original_value: Any = None
    evidence_regions: list[dict[str, Any]] = Field(min_length=1)
    provenance: dict[str, Any] = Field(min_length=1)


class FieldDecisionInput(BaseModel):
    model_config = {"extra": "forbid"}
    action: FieldReviewAction
    corrected_value: Any | None = None
    reason_code: str = Field(min_length=1, max_length=200)
    decided_at: datetime

    @model_validator(mode="after")
    def correction_needs_value(self) -> "FieldDecisionInput":
        if (self.action is FieldReviewAction.CORRECT) != (self.corrected_value is not None):
            raise ValueError("Only CORRECT decisions require corrected_value")
        return self


class FieldAdjudicationInput(BaseModel):
    model_config = {"extra": "forbid"}
    status: FieldAdjudicationStatus
    rationale_code: str = Field(min_length=1, max_length=200)
    adjudicated_at: datetime

class LabelInput(BaseModel):
    model_config = {"extra": "forbid"}
    label_schema_version: str = Field(min_length=1, max_length=80)

class DatasetInput(BaseModel):
    model_config = {"extra": "forbid"}
    dataset_name: str = Field(min_length=1, max_length=200)
    label_ids: list[UUID] = Field(min_length=1)
    manifest: dict[str, Any] = Field(min_length=1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(os.environ.get("IDP_LOG_LEVEL", "INFO"))
    apply_migrations(settings.database_url)
    pool = create_pool(settings.database_url)
    app.state.settings = settings
    app.state.pool = pool
    from idp_platform.storage.improvement_ledger import ImprovementLedger

    app.state.ledger = ImprovementLedger(pool)
    app.state.repository = ExecutionRepository(pool, ledger=app.state.ledger)
    app.state.packet_repository = PacketRepository(pool)
    app.state.field_reviews = FieldReviewRepository(pool)
    app.state.datasets = DatasetRepository(pool)
    app.state.playground = PlaygroundRepository(pool)
    app.state.patterns = PatternMemoryRepository(pool)
    app.state.releases = ReleaseRepository(pool, ledger=app.state.ledger)
    app.state.ops = OpsRepository(pool)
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

app.include_router(playground_router)
app.include_router(promotion_router)
app.include_router(ops_router)


@app.middleware("http")
async def request_correlation(request: Request, call_next):
    """Authenticate API callers and attach a bounded correlation ID."""
    supplied = request.headers.get("X-Request-ID", "").strip()
    request_id = supplied if 1 <= len(supplied) <= 128 else str(uuid4())
    request.state.request_id = request_id
    path = request.url.path
    if path.startswith(("/v1/", "/review/")):
        public_playground = path == "/v1/playground/capabilities" or (
            path == "/v1/playground/dev-token" and request.method == "POST"
        )
        if not public_playground:
            try:
                request.state.principal = principal_from_request(request)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


app.add_middleware(ObservabilityMiddleware)  # outermost: logs and counts every response, including auth failures


def _principal(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise HTTPException(401, "Bearer authentication is required")
    return principal


_BINARY_SOURCES = {"application/pdf", "image/png", "image/jpeg", "image/tiff"}
_PARSE_SOURCES = {"application/vnd.idp.parse+json", "application/json"}


def _require_supported_source(media_type: str, content: bytes) -> None:
    """Refuse unsupported or mislabelled sources at intake instead of queueing work that can only fail."""
    from idp_platform.providers.parser_gateway import sniff_media_type

    if media_type in _BINARY_SOURCES:
        try:
            actual = sniff_media_type(content)
        except ValueError as exc:
            raise HTTPException(415, "Content is not a supported PDF or image") from exc
        if actual != media_type:
            raise HTTPException(415, "Declared media type does not match the content")
    elif media_type in _PARSE_SOURCES:
        try:
            parsed = json.loads(content)
        except ValueError as exc:
            raise HTTPException(415, "A saved parse artifact must be valid JSON") from exc
        if not isinstance(parsed, dict):
            raise HTTPException(415, "A saved parse artifact must be a JSON object")
    else:
        raise HTTPException(415, "Unsupported source media type; upload a PDF, PNG, JPEG, TIFF or saved parse artifact")


def _tenant(request: Request) -> str:
    """Return the tenant asserted by a validated OIDC principal only."""
    return _principal(request).tenant_id


def _require(request: Request, *roles: str) -> Principal:
    principal = _principal(request)
    require_role(principal, *roles)
    return principal


def _learning_authorization(principal: Principal) -> tuple[ConsentState, dict[str, bool]]:
    """Project consent and permissions from signed claims, never the request body."""
    recognized = [state for state in ConsentState if state.value in principal.consent]
    if len(recognized) != 1:
        raise HTTPException(403, "Principal must assert exactly one valid consent state")
    return recognized[0], {"candidate_generation": "candidate_generation" in principal.permissions}


@app.get("/", include_in_schema=False)
def studio_root() -> RedirectResponse:
    """Open Studio UI from the default URL (browsers often request ``/``)."""
    return RedirectResponse(url="/playground", status_code=307)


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


def _register_package(
    request: Request,
    *,
    tenant: str,
    content: bytes,
    media_type: str,
    sector_id: str,
    document_type_id: str,
    type_version: str,
    idempotency_key: str,
    intake_meta: dict[str, Any] | None = None,
) -> JSONResponse:
    settings = request.app.state.settings
    from idp_platform.domains.tenant_pack import (
        load_tenant_runtime,
        make_tenant_binding,
        tenant_element_snapshot_refs,
        tenant_retry_policy,
        tenant_routing_profile,
        tenant_type_snapshot,
    )
    from idp_platform.learning.tenant_overlays import hydrate_tenant_overlays

    hydrate_tenant_overlays(request.app.state.pool, tenant)
    tenant_row = load_tenant_runtime(request.app.state.pool, tenant, document_type_id)
    try:
        if tenant_row and tenant_row.get("status") == "draft_extract":
            snapshot = tenant_type_snapshot(tenant_row)
            binding = make_tenant_binding(tenant_row)
            retry_policy = tenant_retry_policy(tenant_row)
            routing_profile = tenant_routing_profile(tenant_row)
            element_contract = binding.element_contract
            element_skill_snapshots, element_cell_snapshots = tenant_element_snapshot_refs(tenant_row)
        else:
            snapshot = resolve_type_snapshot(sector_id, document_type_id, type_version)
            binding = resolve_domain_binding(sector_id, document_type_id, type_version)
            retry_policy = resolve_retry_policy(binding)
            routing_profile = resolve_routing_profile(binding)
            element_contract = binding.element_contract
            element_skill_snapshots, element_cell_snapshots = resolve_element_snapshot_refs(binding)
    except (UnknownTypeSnapshot, UnknownElementSnapshot) as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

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
            routing_profile=asdict(routing_profile),
            element_skill_snapshots=element_skill_snapshots,
            element_cell_snapshots=element_cell_snapshots,
        )),
        graph_version=graph_build.graph_version,
        state_schema_version=graph_build.state_schema_version,
    )
    try:
        result = request.app.state.repository.submit_package(submission)
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    payload: dict[str, Any] = {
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
    }
    if intake_meta:
        payload["intake"] = intake_meta
    return JSONResponse(status_code=202 if result.created else 200, content=payload)


def _read_upload(settings: Any, file: UploadFile) -> tuple[bytes, str]:
    content = file.file.read(settings.max_upload_bytes + 1)
    if not content:
        raise HTTPException(400, "Uploaded file is empty")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, f"Upload exceeds {settings.max_upload_bytes} bytes")
    media_type = file.content_type or "application/octet-stream"
    _require_supported_source(media_type, content)
    return content, media_type


@app.post("/v1/intake", status_code=202)
def submit_intake(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Upload-first intake: classify locally and route to a registered harness when confident."""
    _require(request, "operator", "reviewer", "admin")
    tenant = _tenant(request)
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    settings = request.app.state.settings
    content, media_type = _read_upload(settings, file)
    from idp_platform.learning.tenant_overlays import hydrate_tenant_overlays

    hydrate_tenant_overlays(request.app.state.pool, tenant)
    try:
        route, _parse = route_automatic_intake(media_type=media_type, content=content, tenant_id=tenant)
    except IntakeRoutingError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    assert isinstance(route, AutomaticIntakeRoute)
    return _register_package(
        request,
        tenant=tenant,
        content=content,
        media_type=media_type,
        sector_id=route.sector_id,
        document_type_id=route.document_type_id,
        type_version=route.type_version,
        idempotency_key=idempotency_key,
        intake_meta={
            "mode": "automatic",
            "disposition": route.disposition.value,
            "reason_code": route.reason_code,
            "document_type_id": route.document_type_id,
            "execution_plan": route.execution_plan,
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


@app.post("/v1/packages", status_code=202)
def submit_package(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    sector_id: Annotated[str, Form()] = "trade_finance",
    document_type_id: Annotated[str, Form()] = "bill_of_lading",
    type_version: Annotated[str, Form()] = "v1",
) -> JSONResponse:
    tenant = _tenant(request)
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    content, media_type = _read_upload(request.app.state.settings, file)
    return _register_package(
        request,
        tenant=tenant,
        content=content,
        media_type=media_type,
        sector_id=sector_id,
        document_type_id=document_type_id,
        type_version=type_version,
        idempotency_key=idempotency_key,
        intake_meta={"mode": "fixture_override"},
    )


@app.get("/v1/packages/{run_id}")
def get_package(
    request: Request,
    run_id: UUID,
) -> dict:
    row = request.app.state.repository.get_package(_tenant(request), run_id)
    if row is None:
        raise HTTPException(404, "Package not found")
    return {key: (str(value) if isinstance(value, UUID) else value) for key, value in row.items()}


@app.get("/v1/runs/{run_id}")
def get_run(request: Request, run_id: UUID) -> dict:
    """Agent/chat alias for package status."""
    return get_package(request, run_id)


@app.get("/v1/runs/{run_id}/events")
def get_run_events(request: Request, run_id: UUID) -> list[dict]:
    return get_events(request, run_id)


@app.get("/v1/packages/{run_id}/events")
def get_events(
    request: Request,
    run_id: UUID,
) -> list[dict]:
    rows = request.app.state.repository.list_events(_tenant(request), run_id)
    if rows is None:
        raise HTTPException(404, "Package not found")
    return rows


@app.post("/v1/packages/{run_id}/learning-evidence", status_code=202)
def capture_learning_evidence(
    request: Request,
    run_id: UUID,
    evidence: LearningEvidenceInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Store a correction, adjudication, or blind audit in its final raw format.

    This endpoint intentionally has no side effect on runtime prompts, rules,
    routing, candidate generation, or model training.
    """
    principal = _require(request, "reviewer", "admin")
    tenant = principal.tenant_id
    consent_state, permission_scope = _learning_authorization(principal)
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
                reviewer_id=principal.subject,
                reviewed_at=evidence.reviewed_at.isoformat(),
                adjudication_status=evidence.adjudication_status,
                consent_state=consent_state,
                permission_scope=permission_scope,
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


@app.post("/v1/learning-candidates", status_code=202)
def create_learning_candidate(
    request: Request,
    candidate: LearningCandidateInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Create a governed draft; it cannot change a live skill, cell, or route."""
    tenant = _require(request, "reviewer", "admin").tenant_id
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    payload = candidate.model_dump(mode="json")
    request_digest = hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    try:
        result = request.app.state.repository.create_learning_candidate(
            CandidateSubmission(
                tenant_id=tenant, evidence_id=candidate.evidence_id,
                idempotency_key=idempotency_key.strip(), request_digest=request_digest,
                candidate_kind=candidate.candidate_kind, element_kind=candidate.element_kind,
                document_type_id=candidate.document_type_id, proposal=candidate.proposal,
                provenance=candidate.provenance,
            )
        )
    except PackageNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except CandidateIneligible as exc:
        raise HTTPException(422, str(exc)) from exc
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(status_code=202 if result.created else 200, content={
        "candidate_id": str(result.candidate_id), "created": result.created,
        "status": result.status.value, "learning_action": "draft_only",
    })


@app.get("/v1/learning-candidates")
def list_learning_candidates(
    request: Request,
) -> list[dict[str, Any]]:
    """Inspect tenant-scoped drafts; promotion and mutation endpoints do not exist."""
    _require(request, "reviewer", "admin")
    return request.app.state.repository.list_learning_candidates(_tenant(request))


@app.post("/v1/packages/{run_id}/review-decision", status_code=202)
def submit_review_decision(
    request: Request,
    run_id: UUID,
    decision: ReviewDecisionInput,
) -> JSONResponse:
    """Persist a decision, then enqueue a same-thread graph resume.

    The decision endpoint never invokes LangGraph itself. That separation keeps
    the decision durable even if a worker is unavailable at submission time.
    """
    principal = _require(request, "reviewer", "admin")
    tenant = principal.tenant_id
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
                reviewer_id=principal.subject,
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


def _field_request_digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


@app.post("/v1/packages/{run_id}/field-occurrences", status_code=202)
def register_field_occurrence(
    request: Request, run_id: UUID, occurrence: FieldOccurrenceInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    """Register immutable, parser-grounded field evidence before review."""
    principal = _require(request, "reviewer", "admin")
    result = request.app.state.field_reviews.register_occurrence(FieldOccurrenceSubmission(
        tenant_id=principal.tenant_id, run_id=run_id, idempotency_key=idempotency_key,
        request_digest=_field_request_digest(occurrence.model_dump(mode="json")),
        **occurrence.model_dump(),
    ))
    return JSONResponse(status_code=202 if result.created else 200, content={
        "occurrence_id": str(result.record_id), "created": result.created,
    })


@app.get("/v1/packages/{run_id}/field-occurrences")
def list_field_occurrences(request: Request, run_id: UUID) -> list[dict[str, Any]]:
    _require(request, "reviewer", "admin")
    return request.app.state.field_reviews.list_occurrences(_tenant(request), run_id)


@app.post("/v1/field-occurrences/{occurrence_id}/decisions", status_code=202)
def record_field_decision(
    request: Request, occurrence_id: UUID, decision: FieldDecisionInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    principal = _require(request, "reviewer", "admin")
    result = request.app.state.field_reviews.record_decision(FieldReviewSubmission(
        tenant_id=principal.tenant_id, occurrence_id=occurrence_id, idempotency_key=idempotency_key,
        request_digest=_field_request_digest(decision.model_dump(mode="json")), action=decision.action,
        corrected_value=decision.corrected_value, reason_code=decision.reason_code,
        reviewer_id=principal.subject, decided_at=decision.decided_at,
    ))
    return JSONResponse(status_code=202 if result.created else 200, content={
        "field_decision_id": str(result.record_id), "created": result.created,
        "runtime_mutation": "none",
    })


@app.post("/v1/field-decisions/{field_decision_id}/adjudications", status_code=202)
def adjudicate_field_decision(
    request: Request, field_decision_id: UUID, adjudication: FieldAdjudicationInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    principal = _require(request, "admin")
    result = request.app.state.field_reviews.adjudicate(FieldAdjudicationSubmission(
        tenant_id=principal.tenant_id, field_decision_id=field_decision_id, idempotency_key=idempotency_key,
        request_digest=_field_request_digest(adjudication.model_dump(mode="json")), status=adjudication.status,
        adjudicator_id=principal.subject, rationale_code=adjudication.rationale_code,
        adjudicated_at=adjudication.adjudicated_at,
    ))
    return JSONResponse(status_code=202 if result.created else 200, content={
        "adjudication_id": str(result.record_id), "created": result.created,
        "runtime_mutation": "none",
    })


@app.post("/v1/field-adjudications/{adjudication_id}/labels", status_code=202)
def create_learning_label(
    request: Request, adjudication_id: UUID, label: LabelInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    principal = _require(request, "admin")
    result = request.app.state.datasets.create_label(LabelSubmission(
        tenant_id=principal.tenant_id, adjudication_id=adjudication_id, idempotency_key=idempotency_key,
        request_digest=_field_request_digest(label.model_dump()), label_schema_version=label.label_schema_version,
    ))
    return JSONResponse(status_code=202 if result.created else 200, content={"label_id": str(result.record_id), "created": result.created, "runtime_mutation": "none"})


@app.post("/v1/datasets", status_code=202)
def create_dataset_snapshot(
    request: Request, dataset: DatasetInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    principal = _require(request, "admin")
    result = request.app.state.datasets.create_dataset(DatasetSubmission(
        tenant_id=principal.tenant_id, idempotency_key=idempotency_key,
        request_digest=_field_request_digest(dataset.model_dump(mode="json")), dataset_name=dataset.dataset_name,
        label_ids=tuple(dataset.label_ids), manifest=dataset.manifest,
    ))
    return JSONResponse(status_code=202 if result.created else 200, content={"dataset_id": str(result.record_id), "created": result.created, "status": "DRAFT", "runtime_mutation": "none"})


@app.get("/review/packages/{run_id}", response_class=HTMLResponse)
def field_review_surface(request: Request, run_id: UUID) -> HTMLResponse:
    """Small local server-rendered inspection surface; mutations remain API-only."""
    principal = _require(request, "reviewer", "admin")
    rows = request.app.state.field_reviews.list_occurrences(principal.tenant_id, run_id)
    items = "".join(
        "<li><strong>{}</strong> ({}) — original: <code>{}</code>; decisions: {}</li>".format(
            html.escape(row["field_id"]), html.escape(row["element_type"]),
            html.escape(json.dumps(row["original_value"])), html.escape(json.dumps(row["decisions"])),
        ) for row in rows
    ) or "<li>No registered field occurrences.</li>"
    return HTMLResponse(
        f"<!doctype html><title>Field review</title><main><h1>Field review</h1>"
        f"<p>Run {html.escape(str(run_id))}; reviewer {html.escape(principal.subject)}.</p>"
        f"<p>Corrections are append-only and do not mutate runtime configuration.</p><ul>{items}</ul></main>"
    )


class PacketInput(BaseModel):
    model_config = {"extra": "forbid"}
    sector_id: str = Field(min_length=1, max_length=80)
    packet_type_id: str = Field(min_length=1, max_length=80)
    packet_version: str = Field(min_length=1, max_length=80)


class SourceArtifactInput(BaseModel):
    model_config = {"extra": "forbid"}
    artifact_id: str = Field(min_length=1, max_length=500)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    media_type: str = Field(min_length=1, max_length=200)
    byte_length: int = Field(gt=0, strict=True)


class PacketDocumentInput(BaseModel):
    model_config = {"extra": "forbid"}
    source_artifact: SourceArtifactInput
    original_pages: list[Annotated[int, Field(ge=1, le=2_147_483_647, strict=True)]] = Field(min_length=1)
    provenance: dict[str, Any] = Field(min_length=1)


class DocumentStageInput(BaseModel):
    model_config = {"extra": "forbid"}
    disposition: StageDisposition
    provenance: dict[str, Any] = Field(min_length=1)
    reason_code: str | None = Field(default=None, min_length=1, max_length=200)
    document_type_id: str | None = Field(default=None, min_length=1, max_length=80)
    candidate_document_types: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list)
    resolved_pages: list[Annotated[int, Field(ge=1, le=2_147_483_647, strict=True)]] = Field(default_factory=list)


class DocumentRunInput(BaseModel):
    model_config = {"extra": "forbid"}
    run_id: UUID


def _packet_policy(packet: dict):
    try:
        return resolve_packet_manifest(packet["sector_id"], packet["packet_type_id"], packet["packet_version"])
    except (UnknownTypeSnapshot, ValueError) as exc:
        raise HTTPException(409, "Pinned packet manifest is unavailable") from exc


def _packet_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, PackageNotFound):
        return HTTPException(404, str(exc))
    if isinstance(exc, IdempotencyConflict):
        return HTTPException(409, str(exc))
    return HTTPException(400, str(exc))


@app.post("/v1/packets", status_code=202)
def submit_packet(
    request: Request, packet: PacketInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    tenant = _tenant(request)
    if not idempotency_key.strip() or len(idempotency_key) > 200:
        raise HTTPException(400, "Idempotency-Key must contain 1–200 characters")
    try:
        _, manifest_digest = resolve_packet_manifest(packet.sector_id, packet.packet_type_id, packet.packet_version)
    except UnknownTypeSnapshot as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    payload = {**packet.model_dump(), "manifest_digest": manifest_digest}
    try:
        result = request.app.state.packet_repository.submit_packet(PacketSubmission(
            tenant_id=tenant, idempotency_key=idempotency_key.strip(),
            request_digest=PacketRepository._digest(payload), manifest_digest=manifest_digest,
            **packet.model_dump(),
        ))
    except IdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return JSONResponse(status_code=202 if result.created else 200, content={
        "packet_id": str(result.packet_id), "status": result.status.value, "created": result.created,
        "manifest_digest": manifest_digest,
    })


@app.get("/v1/packets/{packet_id}")
def get_packet(
    request: Request, packet_id: UUID,
) -> dict:
    tenant = _tenant(request)
    repository = request.app.state.packet_repository
    packet = repository.get_packet(tenant, packet_id)
    if packet is None:
        raise HTTPException(404, "Packet not found")
    manifest, digest = _packet_policy(packet)
    try:
        completeness = repository.evaluate_completeness(tenant, packet_id, manifest, digest)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {**repository.get_packet(tenant, packet_id), "completeness": completeness}


@app.get("/v1/packets/{packet_id}/events")
def get_packet_events(
    request: Request, packet_id: UUID,
) -> list[dict]:
    events = request.app.state.packet_repository.list_packet_events(_tenant(request), packet_id)
    if events is None:
        raise HTTPException(404, "Packet not found")
    return events


@app.post("/v1/packets/{packet_id}/comparisons")
def evaluate_packet_comparisons(
    request: Request, packet_id: UUID,
) -> dict:
    """Run pinned deterministic comparisons only for an assembled packet."""
    tenant = _tenant(request)
    repository = request.app.state.packet_repository
    packet = repository.get_packet(tenant, packet_id)
    if packet is None:
        raise HTTPException(404, "Packet not found")
    manifest, digest = _packet_policy(packet)
    try:
        return repository.evaluate_comparisons(tenant, packet_id, manifest, digest, request.app.state.settings.artifact_root)
    except (PackageNotFound, ValueError) as exc:
        raise _packet_exception(exc) from exc


@app.get("/v1/packets/{packet_id}/findings")
def get_packet_findings(
    request: Request, packet_id: UUID,
) -> list[dict]:
    try:
        return request.app.state.packet_repository.list_findings(_tenant(request), packet_id)
    except PackageNotFound as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/v1/packets/{packet_id}/documents", status_code=202)
def register_packet_document(
    request: Request, packet_id: UUID, document: PacketDocumentInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    try:
        result = request.app.state.packet_repository.register_document(
            _tenant(request), packet_id, idempotency_key=idempotency_key,
            source_artifact=ArtifactRef(**document.source_artifact.model_dump()),
            original_pages=tuple(document.original_pages), provenance=document.provenance,
        )
    except (PackageNotFound, ValueError) as exc:
        raise _packet_exception(exc) from exc
    return JSONResponse(status_code=202 if result.created else 200, content={
        "packet_document_id": str(result.packet_document_id), "created": result.created,
    })


@app.get("/v1/packets/{packet_id}/documents")
def get_packet_documents(
    request: Request, packet_id: UUID,
) -> list[dict]:
    try:
        return request.app.state.packet_repository.list_documents(_tenant(request), packet_id)
    except PackageNotFound as exc:
        raise _packet_exception(exc) from exc


@app.post("/v1/packets/{packet_id}/documents/{packet_document_id}/run")
def link_packet_document_run(
    request: Request, packet_id: UUID, packet_document_id: UUID, document_run: DocumentRunInput,
) -> dict:
    try:
        created = request.app.state.packet_repository.link_document_run(
            _tenant(request), packet_id, packet_document_id, document_run.run_id,
        )
    except (PackageNotFound, ValueError) as exc:
        raise _packet_exception(exc) from exc
    return {"packet_document_id": str(packet_document_id), "run_id": str(document_run.run_id), "created": created}


@app.post("/v1/packets/{packet_id}/documents/{packet_document_id}/stages/{stage}", status_code=202)
def record_packet_document_stage(
    request: Request, packet_id: UUID, packet_document_id: UUID, stage: DocumentStage,
    result: DocumentStageInput,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> JSONResponse:
    try:
        recorded = request.app.state.packet_repository.record_document_stage(DocumentStageSubmission(
            tenant_id=_tenant(request), packet_id=packet_id, packet_document_id=packet_document_id,
            idempotency_key=idempotency_key, stage=stage, disposition=result.disposition,
            provenance=result.provenance, reason_code=result.reason_code, document_type_id=result.document_type_id,
            candidate_document_types=tuple(result.candidate_document_types), resolved_pages=tuple(result.resolved_pages),
        ))
    except (PackageNotFound, ValueError) as exc:
        raise _packet_exception(exc) from exc
    return JSONResponse(status_code=202 if recorded.created else 200, content={
        "stage_record_id": str(recorded.stage_record_id), "created": recorded.created,
    })


@app.get("/v1/packets/{packet_id}/documents/{packet_document_id}/stages")
def get_packet_document_stages(
    request: Request, packet_id: UUID, packet_document_id: UUID,
) -> list[dict]:
    try:
        return request.app.state.packet_repository.list_document_stages(_tenant(request), packet_id, packet_document_id)
    except PackageNotFound as exc:
        raise _packet_exception(exc) from exc

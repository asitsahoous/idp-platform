# IDP Platform

Local-first, sector-neutral intelligent document processing platform. Trade Finance is the first proving workflow, starting with the supplied Bill of Lading M1 contract.

## Start here

- PLAN.md — build sequence and acceptance reviews
- BUILD_LOG.md — reusable decisions and rationale
- docs/learning-loop.md — selected agent runtime and planned learning lifecycle
- docs/model-reasoning-allocation.md — model and reasoning allocation policy for implementation work
- docs/model-providers.md — local model host choice and setup
- docs/drive-index.md — metadata index of the Google Drive "IDP 2027 Strategy" folder (Drive is the source of truth)
- `docs/code-and-build-audit-2026-11-04.md` — current honest delivery status and source-derived audit

## Current state

The local stack now has PostgreSQL-backed package intake, immutable learning-evidence capture, an append-only execution event log, a transactional outbox, lease/fencing records, durable review parking/resume, filesystem artifact storage, a FastAPI API, and a LangGraph checkpoint adapter. The first executable workflow is Trade Finance → Bill of Lading v1 over the supplied synthetic parse artifact. The API worker accepts canonical parse-artifact JSON for this first slice; it does not yet parse PDFs or images. See PLAN.md for milestone boundaries and BUILD_LOG.md for decisions.

## IDP 2027 UI-only prototype (static)

Clickable Iron Mountain InSight DXP IDP 2027 walkthrough: 6 product surfaces, 5 personas, and all 12 PRD epics (66 story journeys). All data is mocked in the frontend. There is no backend.

```sh
npm install
npm run dev      # http://127.0.0.1:5173
npm run build    # static files in dist/
npm run preview  # http://127.0.0.1:4173
```

`dist/` is a static site (Vite). Serve that folder from any static host. Primary nav: Playground, Review, Router/Rules, Eval/Flywheel, Trust, Commercials/Partner, plus the Epic catalog (`#/epics/1` … `#/epics/12/12.4`).

## Planned layout

- src/idp_platform/api/ — local API boundary
- src/idp_platform/runtime/ — workflow state, graph nodes, orchestration
- src/idp_platform/contracts/ — sector-neutral data contracts
- src/idp_platform/domains/ — versioned domain/type packs; Trade Finance first
- src/idp_platform/evaluation/ — reproducible metrics and run manifests
- src/idp_platform/storage/ — database and artifact-store ports/adapters
- src/idp_platform/providers/ — parser/model gateway interfaces and fixture adapters
- infra/ — local and later cloud deployment definitions
- fixtures/ — non-customer sample artifacts and expected outputs
- docs/ — architecture and operational notes

## Local data and credentials

Keep local databases, uploaded documents, generated artifacts, credentials, and .env files outside Git. Start from .env.example; never commit secrets or customer content.

## Run locally

PostgreSQL 17 and Ollama are installed as local services on the development Mac. From this repository:

```sh
cp .env.example .env
uv sync
uv run idp migrate
```

Run the supplied fixture directly through the durable LangGraph workflow and score its manifest against the separate expected-output file:

```sh
uv run idp fixture-run
uv run idp fixture-score .data/artifacts/runs/<run-id>/manifest.json \
  --output reports/bill-of-lading-m1-fixture-evaluation.json
```

For the API path, use two terminals:

```sh
uv run idp serve
uv run idp worker
```

Submit the canonical parse fixture (this is the parser boundary for M1):

```sh
curl -X POST http://127.0.0.1:8000/v1/packages \
  -H 'Idempotency-Key: bol-demo-001' \
  -F 'file=@src/idp_platform/domains/trade_finance/bill_of_lading/v1/fixture_parse_artifact.json;type=application/json' \
  -F 'sector_id=trade_finance' \
  -F 'document_type_id=bill_of_lading' \
  -F 'type_version=v1'
```

The response includes `run_id`. Inspect it with `GET /v1/packages/{run_id}` and its event history with `GET /v1/packages/{run_id}/events`. API docs are available at `/docs`. The default model provider remains `fixture`; the M1 harness is deterministic and does not call Ollama or a hosted service.

The supplied fixture intentionally raises a low-legibility exception. The worker prepares a review case and parks the LangGraph thread. Record a decision; the worker will consume the queued resume request on the same `run_id` thread:

```sh
curl -X POST http://127.0.0.1:8000/v1/packages/<run-id>/review-decision \
  -H 'Content-Type: application/json' \
  -d '{
    "decision_id": "11111111-1111-4111-8111-111111111111",
    "action": "ACCEPT_EXCEPTIONS",
    "reviewer_id": "reviewer-demo",
    "decided_at": "2026-11-04T20:00:00-08:00",
    "rationale_code": "fixture_review"
  }'
```

This M1 API has two package-level actions: `ACCEPT_EXCEPTIONS` and `REJECT_PACKAGE`. M4 extends it to field-level corrections, rescan, claims, and adjudication.

When a reviewer or blind-audit system produces evidence, capture it in the final learning-event format now; it is stored but does not change the active runtime or train a model:

```sh
curl -X POST http://127.0.0.1:8000/v1/packages/<run-id>/learning-evidence \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: correction-demo-001' \
  -d '{
    "event_kind": "CORRECTION",
    "document_id": "source-fixture-bol-0001",
    "field_id": "consignee_name",
    "element_type": "KeyValue",
    "original_value": "MERIDIAN BANK",
    "corrected_value": null,
    "value_kind": "SOURCE_TRUTH",
    "reason_code": "MISSING_VALUE",
    "exception_trigger": "consignee_missing",
    "source_page": 1,
    "evidence_regions": [{"element_id": "doc_e06", "page": 1}],
    "reviewer_id": "reviewer-demo",
    "reviewed_at": "2026-11-04T20:00:00-08:00",
    "consent_state": "EVALUATION_AND_CALIBRATION_ONLY",
    "permission_scope": {"tenant": "local-dev", "purposes": ["evaluation", "calibration"]},
    "provenance": {"source": "manual-review"}
  }'
```

The next M3 increment provides immutable classification and segmentation result
capture, logical packet documents with original source page references, and
packet/document HTTP inspection. See [docs/m3-stage-records.md](docs/m3-stage-records.md)
for the API boundary, disposition rules, and the work still deferred.

# API Integration recipes (Studio)

All snippets: `Authorization: Bearer <token>`, `Idempotency-Key: <uuid>` on POST, host = this origin. Never `api-key`, never remote prod hosts, never competitor names.

## Parse / Classify / Split / automatic intake

1. `POST /v1/intake` multipart `file`
2. Poll `GET /v1/playground/runs/{run_id}` until COMPLETED, WAITING_REVIEW, PARKED, FAILED
3. Parse: `GET /v1/playground/runs/{run_id}/artifacts/{parse_artifact_id}` when role=parse exists

## Extract fixture

1. `POST /v1/playground/quick-run` JSON `{"sample_id":"commercial_invoice"}`
2. Same poll

## Extract pinned override (developer)

1. `POST /v1/packages` with sector_id, document_type_id, type_version + file
2. Same poll

## Advisory classify/split

`POST /v1/playground/packets/{packet_id}/documents/{id}/stage-execution`  
Append-only; KNOWN does not accept; split is proposed not applied.

## This run

Skip submit. GET run, GET artifacts, GET `/v1/runs/{run_id}/events`.

## Fan-out

Parent lists `child_run_ids`. Poll each. Review-required is a parked graph, not HTTP 500.

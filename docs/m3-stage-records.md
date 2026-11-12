# M3 classification and segmentation records

> Canonical M3 overview: [m3-packet-classification-segmentation.md](m3-packet-classification-segmentation.md). This file is the HTTP and rollup increment.

This increment captures explicit stage results. It does not run a classifier,
split PDFs, create extraction runs, execute packet comparisons, or accept a
packet. The current package upload remains canonical parse-artifact JSON.

A packet document represents one logical document. Register its immutable
`source_artifact` (`artifact_id`, SHA-256, media type, and byte length), ordered
1-based `original_pages`, and provenance before classification is available.
For example, pages `[2, 5]` continue to reference pages 2 and 5 of that original
artifact; they are never renumbered to 1 and 2. A future splitter registers each
logical document with the same original artifact reference and its own page
selection. Reference registration stores a declaration; it does not fetch or
verify source bytes. Linking an existing extraction requires an exact match to
that run's durable source reference, tenant, sector, and known document type.

Each stage result copies the document's source and page snapshot from PostgreSQL.
Callers supply the outcome and provenance, never these snapshots or a document
status. `CLASSIFICATION` and `SEGMENTATION` independently support `KNOWN`,
`UNKNOWN`, `AMBIGUOUS`, `FAILED`, and `INCOMPLETE`. Non-known results require a
reason. Known classification selects exactly one type; ambiguous classification
carries at least two distinct candidate types without selecting one. Known
segmentation resolves exactly the registered original pages. Unresolved
segmentation leaves `resolved_pages` empty and preserves its evidence in
provenance.

Results and packet events are append-only. A later observation appends a new
record; the latest database sequence for each stage controls rollup. An
idempotency key is scoped to one packet document across both stages. Repeating
it with the same payload returns the original record without changing which
record is latest; a different payload returns 409. Document registration keys
are scoped to their packet. Packet locking serializes concurrent appends.

Document status is computed from the latest durable stage records and linked
package result whenever documents or completeness are read. Both stages must
be known, the extraction must be completed, and its `EXECUTION_COMPLETED` event
must contain `AUTO_ACCEPTED` or `ACCEPTED_AFTER_REVIEW` before the document is
`COMPLETED`. An unresolved stage exposes document `acceptance_state` as
`NOT_EVALUATED`, even if its underlying package had an accepted result. The raw
package value is separately visible as `package_acceptance_state`.

Rollup checks stages in pipeline order, using this exact precedence:

1. Missing classification yields `RECEIVED`; failed classification yields
   `FAILED`; unknown, ambiguous, or incomplete classification yields
   `CLASSIFICATION_EXCEPTION`. A known type that conflicts with the linked run
   also yields `CLASSIFICATION_EXCEPTION`.
2. Only known, matching classification permits evaluation of segmentation.
   Missing segmentation yields `RECEIVED`; failed segmentation yields `FAILED`;
   unknown, ambiguous, or incomplete segmentation yields `SEGMENTATION_EXCEPTION`.
3. Only known classification and segmentation permit evaluation of the package.
   A failed or version-blocked package yields `FAILED`. A completed, accepted
   package yields `COMPLETED`; completed rejected/exceptioned results yield
   `FAILED`; all other package states/results yield `PROCESSING`.

Downstream failures remain visible in the separate stage/package fields and
history. They cannot replace an earlier unresolved stage's rollup status.

Packet inspection refreshes completeness from those results. Missing, unknown,
ambiguous, failed, unaccepted, and still-processing documents keep it
`INCOMPLETE`; only resolved, accepted results for all required types reach
`READY_FOR_VERIFICATION`. No endpoint emits packet auto-acceptance or rejection.
A new attachment, registration, link, or stage result immediately invalidates
any stored ready status. Set-scoped comparisons remain deferred.

Migration 008 backfills existing attachments with their durable source artifact.
It preserves existing provenance and leaves undeclared original pages empty;
it invents neither page references nor successful stages. Such legacy
attachments stay incomplete. During the same upgrade transaction, packets with
legacy attachments in `READY_FOR_VERIFICATION`, `REVIEW_REQUIRED`, or `COMPLETED`
are reset to `INCOMPLETE`. Each transition appends a
`PACKET_READINESS_INVALIDATED` event containing the prior status, missing-stage
reason, and migration version; existing events remain unchanged. Readiness is
therefore invalidated before any later inspection or completeness refresh.
The compatibility `attach_document` method accepts
an explicit page declaration for new attachments; the HTTP registration path
requires it from the start.

## HTTP boundary

All routes use `X-Tenant-ID` (default `local-dev`). Create and stage capture
requests require `Idempotency-Key`; initial writes return 202 and exact replays
return 200. Unknown or cross-tenant resources return 404. Invalid stage shapes
return 400 or 422; conflicting retries return 409. `original_pages` and
`resolved_pages` accept only integers from 1 through 2147483647, the positive
PostgreSQL `INTEGER` range. Out-of-range or non-integer page inputs return 422
before a database write; repository callers receive a validation error.

| Method | Path | Behavior |
| --- | --- | --- |
| POST | `/v1/packets` | Pin the registered packet manifest from sector/type/version |
| GET | `/v1/packets/{packet_id}` | Inspect packet and refreshed completeness |
| GET | `/v1/packets/{packet_id}/events` | Inspect append-only packet history |
| POST | `/v1/packets/{packet_id}/documents` | Register source reference, original pages, provenance |
| GET | `/v1/packets/{packet_id}/documents` | Inspect independently derived document results |
| POST | `/v1/packets/{packet_id}/documents/{document_id}/run` | Bind one matching extraction run exactly once |
| POST | `/v1/packets/{packet_id}/documents/{document_id}/stages/{stage}` | Append a classification or segmentation result |
| GET | `/v1/packets/{packet_id}/documents/{document_id}/stages` | Inspect all immutable stage records in order |

For known classification, submit:

```json
{"disposition":"KNOWN","document_type_id":"bill_of_lading","provenance":{"provider":"declared","version":"1"}}
```

For ambiguous classification, submit with a new idempotency key:

```json
{"disposition":"AMBIGUOUS","candidate_document_types":["bill_of_lading","commercial_invoice"],"reason_code":"mixed_headers","provenance":{"provider":"declared","version":"1"}}
```

For known segmentation of a document registered on original pages 2 and 5:

```json
{"disposition":"KNOWN","resolved_pages":[2,5],"provenance":{"provider":"declared","version":"1"}}
```

Run the real PostgreSQL acceptance suite in its provisioned, retained database:

```sh
LANGGRAPH_STRICT_MSGPACK=true uv run python scripts/run_m0_acceptance.py
```

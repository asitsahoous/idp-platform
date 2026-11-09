# Iron Mountain IDP Studio — product specification

**Surface:** the operator/developer **product** (not the processor lab).  
**Lab:** [`iron-mountain-idp-playground-lab.md`](iron-mountain-idp-playground-lab.md)  
**Safety:** [`iron-mountain-studio-build-plan.md`](iron-mountain-studio-build-plan.md)  
**UI name:** Iron Mountain IDP Studio  
**Default route:** `/playground` HTML, hash `#/process`

Studio is where real work happens: intake, jobs, types, packets, review, evaluation, governance, integration. Playground is linked from Process but is a separate lab.

## Information architecture

```text
Process     hub: How it works, Run intake, recent, needs attention, entry to Playground
Jobs        all durable runs
Types       69-type registry (modeled vs recognized)
Packets     completeness + findings
Review      HITL queue
Evaluate    scorecards
Govern      candidates / releases (read-only)
Integrate   JWT, processor recipes, event catalog
```

Chrome on every page: wordmark, “Processing stays on this machine”, tabs, bearer token / Mint dev token.

## Process hub (`#/process`)

1. **How it works** (five steps, in-product): Parse artifact → Classify against taxonomy → Split pages → Pin harness → Extract or review.
2. **Run intake:** dropzone; no type picker; SHA-256 after accept; **Run intake** → `POST /v1/intake` → `#/jobs/{id}`. Developer override collapsed.
3. **Open Playground:** four processor cards linking `#/playground/parse` etc.
4. **Samples:** invoice fixture, mixed packet, COI, parse PDFs (same IDs as lab).
5. **Recent** (8) and **Needs attention**.
6. **Activity:** processor, file/sample, pages, duration, created, status, Open.

Empty (token, no runs): How it works + intake + Playground cards. Never a blank table as the only content.

No token: “Enter a bearer token to begin.” Mint available in test.

## Jobs (`#/jobs`, `#/jobs/{id}`)

Unified console. Columns: Run, Processor (dominant lens), File or sample, Type, Pages, Duration, Created, Status, Open.

Filters: All, In progress, Completed, Failed, Needs review. Search: run id, type, filename, sample id.

Open → shared run canvas (`#/jobs/{id}?lens=`). Failed rows remain openable. No delete.

Nav may show a review-count hint derived from WAITING_REVIEW / PARKED.

## Types (`#/types`, `#/types/{id}`)

Replaces “Browse registry”. List: type_id, display name, status, family, markers, extract yes/no, Open.

Detail: markers, typical elements, harness fields, routing baseline. CTA **Run extract sample** when a fixture exists. No schema editor.

## Packets, Review, Evaluate, Govern

Existing behavior, product-finished empty states:

- Packets: fan-out parents first-class; Open child job.
- Review: queue → canvas lens extract or classify.
- Evaluate: separate metrics, no blended score.
- Govern: read-only candidates/releases; no promote/rollback buttons.

## Integrate (`#/integrate`)

JWT explanation; Mint is header-only in test. Four processor recipes (see API recipes doc). Event catalog. Pins. No hosted keys.

## Shared run canvas (product)

Opened from Jobs, Review, or after intake. Header: breadcrumb Process/Jobs / short id / type, Copy run id, API Integration, status. Switcher Parse | Classify | Split | Extract changes lens only. Document stays on the left.

## Success

An operator can upload without a type, find the job, open Types to see why extract did or did not run, and copy a Bearer poll from Integrate. A developer can jump to Playground without leaving the product chrome.

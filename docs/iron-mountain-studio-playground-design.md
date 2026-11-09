# Iron Mountain IDP Studio — complete playground design

**Status:** index · 2026-11-08 (America/Los_Angeles)  
**Split:** product [`iron-mountain-idp-studio-product.md`](iron-mountain-idp-studio-product.md) · lab [`iron-mountain-idp-playground-lab.md`](iron-mountain-idp-playground-lab.md) · screens [`iron-mountain-idp-screen-inventory.md`](iron-mountain-idp-screen-inventory.md) · journeys [`iron-mountain-idp-user-journeys.md`](iron-mountain-idp-user-journeys.md) · recipes [`iron-mountain-idp-api-recipes.md`](iron-mountain-idp-api-recipes.md) · copy [`iron-mountain-idp-copy-deck.md`](iron-mountain-idp-copy-deck.md) · samples [`iron-mountain-idp-samples-map.md`](iron-mountain-idp-samples-map.md)  
**Product name in UI:** **Iron Mountain IDP Studio**  
**Safety source of truth:** [`iron-mountain-studio-build-plan.md`](iron-mountain-studio-build-plan.md)  
**Taxonomy:** [`document-type-taxonomy.md`](document-type-taxonomy.md) (69 types: 6 modeled, 63 recognized)

Study other document-AI consoles for **layout and click rhythm only**. Do not put competitor names, domains, pink chrome, `api-key` headers, billing, or live schema editors in Studio.

---

## 1. What we got wrong, and the rethink

The engine already does the hard work: upload-first `POST /v1/intake`, durable stages (parse → classify → split → route → extract), pinned harnesses, evidence, HITL, registry, jobs.

The **surface** taught the wrong first question.

| Old home cards | Actual user question |
|---|---|
| Run intake / Invoice fixture / Mixed packet / Browse registry | “Which **capability** am I proving?” |

Those four shortcuts are still valuable. They are **not** the four processors. A developer arriving from a modern IDP playground expects:

**Parse · Classify · Split · Extract** as the first row, document always in view, Configuration | Result | Timeline | API on the right, one **Run** button, and copyable submit+poll for *this* processor.

Iron Mountain’s difference (this is the product, not a limitation):

- One **governed runtime**, four **lenses**.
- The user picks **what to inspect and which sample to use**, not a mutable pipeline.
- Schema, model, and routing come from **Registry pins**, never a live editor.
- Unknown / ambiguous / unmodeled types go to **review**, never silent extract.

Seamlessness = **the document never leaves the screen, every stage is named, every API call matches what they just ran.**

---

## 2. Two users, one Studio

### Operator (document person)

“I have a PDF. Process it. Show me what it is, what it split into, and the fields.”

Path: **Mint token → Run intake → watch stages → Result / Review.**

### Developer (integration person)

“I need to prove Parse, then Classify, then Split, then Extract, then copy JWT calls.”

Path: **Processor cards → Try sample → switch lens → API Integration → Runs.**

Both share the same runs, artifacts, and events. The UI never forks into “demo mode” vs “real mode.”

---

## 3. Information architecture

```text
Iron Mountain IDP Studio
│
├── Process          home: processors, intake, samples, recent, needs attention
│   └── Run canvas   / one run, four processor lenses, document always visible
├── Runs             unified job console (all processors, one table)
├── Registry         69 types, modeled vs recognized, harness, fields, routing
├── Packets          completeness + findings (fan-out parents live here too)
├── Review           HITL queue (WAITING_REVIEW / PARKED / unknown / conflict)
├── Evaluate         immutable scorecards (admin)
├── Govern           candidates / releases (read-only until gates)
└── Developer        JWT, recipes, event catalog, pins (no hosted keys)
```

**Chrome (every page)**

```
┌ Iron Mountain IDP Studio                                              ┐
│ Processing stays on this machine · Local                              │
│ Process  Runs  Registry  Packets  Review  Evaluate  Govern  Developer │
│                                              [Mint token] [token •••] │
└───────────────────────────────────────────────────────────────────────┘
```

Hash routes (vanilla JS, no SPA framework):

| Hash | Screen |
|---|---|
| `#/process` | Home |
| `#/process/parse` | Home with Parse card selected + upload focused |
| `#/process/classify` | same, Classify |
| `#/process/split` | same, Split |
| `#/process/extract` | same, Extract |
| `#/runs` | Job console |
| `#/runs/{run_id}` | Run canvas (default lens from `?lens=` or last stage recorded) |
| `#/runs/{run_id}?lens=parse\|classify\|split\|extract` | Forced lens |
| `#/registry` | Type list |
| `#/registry/{type_id}` | Type detail |
| `#/packets` `#/packets/{id}` | Packet list / detail |
| `#/review` | Review queue |
| `#/evaluate` `#/govern` `#/developer` | Existing surfaces, restyled |

Deep links must be copyable. Opening `#/runs/{id}?lens=extract` restores the same canvas.

---

## 4. Where the old four cards live

| Old card | Keep? | New home |
|---|---|---|
| **Run intake** | Yes | **Always-on upload strip** on Process. Primary button **Run intake**. Default path: `POST /v1/intake`, no type picker. |
| **Invoice fixture** | Yes | **Extract → Try sample** (`commercial_invoice`). Also in Samples strip. |
| **Mixed packet** | Yes | **Split → Try sample** (`mixed_lc` + `06_split_lc_packet.pdf`). Also in Samples. |
| **Browse registry** | Yes | **Registry tab** + a text link on Classify and Extract config: “Open registry”. Not a Try-it card. |

**Certificate of insurance** stays as a second Extract sample (proves a second sector), not a fifth processor.

**Developer fixture override** (force sector / type / version) stays inside a collapsed drawer under Run intake. Default closed. Authorized roles only in copy (“Developer override”).

---

## 5. Process home (P1)

The first screen after token. Goal: **choose a processor or drop a file in under five seconds.**

```
┌ Process                                                              ┐
│ TRY PROCESSORS                                                       │
│ ┌ Parse ──────┐ ┌ Classify ───┐ ┌ Split ──────┐ ┌ Extract ────┐     │
│ │ Layout,     │ │ 69 types,   │ │ Page-bounded│ │ Fields,     │     │
│ │ reading     │ │ KNOWN /     │ │ documents,  │ │ evidence,   │     │
│ │ order,      │ │ AMBIGUOUS / │ │ child runs  │ │ pinned      │     │
│ │ boxes       │ │ UNKNOWN     │ │             │ │ harness     │     │
│ │ [Try sample]│ │ [Try sample]│ │ [Try sample]│ │ [Try sample]│     │
│ │ [Upload]    │ │ [Upload]    │ │ [Upload]    │ │ [Upload]    │     │
│ │ [API]       │ │ [API]       │ │ [API]       │ │ [API]       │     │
│ └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘     │
│                                                                      │
│ RUN INTAKE                                                           │
│ [ Drop PDF, PNG, JPEG, TIFF, or saved parse JSON ]                   │
│ File · SHA-256 after accept · no type picker                         │
│ [Run intake]     ▸ Fixture routing (developer override)              │
│                                                                      │
│ SAMPLES                                                              │
│ Parse: simple invoice PDF · multipage report · scanned style         │
│ Classify: any sample (inspect disposition + markers)                 │
│ Split: mixed invoice + packing · 6-page LC packet PDF                │
│ Extract: commercial invoice fixture · COI fixture · fields+table PDF │
│                                                                      │
│ ┌ Recent runs (8) ──────────┐  ┌ Needs attention ─────────────┐      │
│ │ id · processor · type · st│  │ WAITING_REVIEW · unknown     │      │
│ └───────────────────────────┘  └──────────────────────────────┘      │
│ ACTIVITY  Processor · File · Pages · Duration · Created · Status · Open
└──────────────────────────────────────────────────────────────────────┘
```

### Processor card copy (product, not marketing)

| Card | One line | Try sample | Upload does | API recipe |
|---|---|---|---|---|
| **Parse** | PDF or image → pages, blocks, tables, reading order, boxes. | `01_parse_simple_invoice.pdf` via `POST /v1/playground/quick-run` `{sample_id:"parse_simple_invoice"}` | Focus dropzone; after submit, open run with `lens=parse` | Intake + poll + GET parse artifact |
| **Classify** | Match against the registered taxonomy. Modeled types can extract; recognized types go to review. | Same invoice PDF, open `lens=classify` | Dropzone; open `lens=classify` | Intake + inspect `stage_records` CLASSIFICATION; optional advisory `.../stage-execution` |
| **Split** | Mixed packets become page-bounded documents and child runs. | `mixed_lc` JSON **and** `06_split_lc_packet.pdf` | Dropzone; open `lens=split` | Intake + `detected_segments` + poll each `child_run_id` |
| **Extract** | Pinned harness fields with evidence. No live schema editor. | `commercial_invoice` fixture | Dropzone; open `lens=extract` | Intake or pinned `POST /v1/packages` + poll + `manifest.extraction` |

**Selected card** (from `#/process/extract` or last click) gets a navy left border. Upload strip subtitle changes: “This file will open in the Extract lens.”

**Try sample** never asks for a file. **Upload** never requires choosing a processor first; if none is selected, default lens is **the last recorded stage** after the run completes (usually Extract if modeled, Classify if recognized-only, Split if fan-out).

---

## 6. Run canvas (P2) — the product

This is the screen users live on. Pattern: **document left, work right, processors as a mode switcher (not four products).**

```
Process / e14eaa83-c7e / trade_finance/commercial_invoice     [Copy run id]
Status COMPLETED · node END · duration 12s

[ Parse ] [ Classify ] [ Split ] [ Extract ]     [API Integration]  [Run intake again]

┌ Detected docs ┬ Source page + boxes ┬ Right pane ─────────────────────┐
│ Invoice p1    │ [server page image] │ Configuration | Result |        │
│               │ [evidence overlay]  │ Timeline | API                  │
│               │ ◂ Prev  Page 1/1  ▸ │                                 │
│               │ [Show boxes]        │ (content depends on lens)       │
└───────────────┴─────────────────────┴─────────────────────────────────┘
```

### Header rules

- Breadcrumb: `Process / {short_id} / {type or “Classifying…”}`.
- Status chip: PENDING / RUNNING (amber) · COMPLETED (teal) · WAITING_REVIEW / PARKED (amber) · FAILED (red).
- **Copy run id** copies the full UUID.
- **API Integration** opens the modal bound to **current lens + this run_id**.
- There is **no** “change model” or “change schema” in the header.
- **Run intake again** starts a **new** run with a new idempotency key (never mutates this run).

### Processor switcher (Parse | Classify | Split | Extract)

Looks like a segmented control. It does **not** re-execute the graph. It changes:

1. Which boxes draw on the page (parse elements vs field evidence vs segment bounds).
2. Which Configuration / Result copy appears.
3. Which API recipe the modal shows.

If a lens has no data yet (e.g. Extract on an UNKNOWN type), show an honest empty state: “Extraction did not run. Type is recognized-only / review required. Open Classify or Registry.”

### Right pane tabs (always)

| Tab | Purpose |
|---|---|
| **Configuration** | Read-only policy for **this lens** (see §7). |
| **Result** | The human + JSON answer for **this lens**. |
| **Timeline** | Durable events for the whole run (all lenses). |
| **API** | Mini recipe + button to open the full modal. |

### Left rail: detected documents

- One card per segment (or a single “whole file” card).
- Clicking a card sets page range and, if a `child_run_id` exists, offers **Open child**.
- Unknown segment: amber “review required”, no extract lens data.

---

## 7. Configuration per lens (read-only, still useful)

This is how we match “I configured Parse/Extract/Split” **without** a mutable studio.

### Parse configuration

- Accepted media: PDF, PNG, JPEG, TIFF, `application/vnd.idp.parse+json`.
- Max bytes from `/v1/playground/contract`.
- Parser: sandboxed local parser; source SHA-256; page count once parse exists.
- Copy: “Parse writes a canonical artifact. Later stages read it; they do not re-parse ad hoc.”

### Classify configuration

- Classifier version: `marker-rules/2`, `MIN_EVIDENCE = 2`.
- Universe: 69 registered types from Registry (not a prompt box).
- **Advisory test (optional):** subset of `candidate_document_types` for `POST .../stage-execution`. Label: “Compare these types (does not accept the document).”
- Copy: “KNOWN + modeled → extract. KNOWN + recognized-only → review. AMBIGUOUS / UNKNOWN → review + onboarding proposal.”

### Split configuration

- Policy: page-boundary marker transitions; original 1-based pages never renumbered.
- Fan-out: ≥2 extractable segments → parent `SEGMENT_FAN_OUT` + child runs.
- Copy: “Split proposes documents. It does not silently accept the packet.”

### Extract configuration

- Binding: `sector_id / document_type_id / type_version` + type digest.
- Fields list from harness (read-only table: field_id, element kind).
- Routing display: **Deterministic · Structured · Vision** as selected-by-policy pills, not radio buttons the user can flip.
- Developer override: pin a harness via `POST /v1/packages` only from the intake drawer, new run.

---

## 8. Result per lens (what “success” looks like)

### Parse result

Toggles: **Page** | **Readable text** | **Parse JSON**.

- Page: layout boxes (blocks, tables, marks) on the server-rendered image.
- Readable text: concatenated reading-order text (not Markdown-as-product if we do not persist Markdown; say “reading order”).
- Parse JSON: canonical artifact (elements, pages, source_sha256).
- Download/copy JSON.

### Classify result

- Disposition chip: KNOWN / AMBIGUOUS / UNKNOWN / FAILED / INCOMPLETE.
- Selected `document_type_id` or “none”.
- Score table: type, marker hits.
- `extraction_supported`: yes (modeled) or review/onboard (recognized).
- If UNKNOWN: onboarding proposal (`observed_element_kinds`, `salient_terms`, `competing_candidates`) + **Open registry**.

### Split result

- Segment table: pages, type, disposition, child run, Open.
- Packet id + completeness if linked.
- Copy: “Children are separate durable runs. Poll each.”

### Extract result

Toggles: **Fields** | **Manifest JSON**.

- Field cards: value, machine-proposed, confidence, routing line, **Jump to box**, review state.
- Acceptance chip + exception list.
- Missing-evidence fields called out, not hidden.

---

## 9. Click-through journeys (the experience)

These are the scripts UI smoke and the narrated demo must follow.

### Journey A — First five minutes (developer)

1. Open `/playground`. Banner: Processing stays on this machine.
2. **Mint token** (test only). Token stored in sessionStorage; who-line: “Token stored for this tab only.”
3. See four processor cards. Click **Parse → Try sample**.
4. Land on run canvas, lens=Parse, RUNNING then COMPLETED.
5. Toggle Page / Parse JSON. Turn boxes on.
6. Click **Classify** in the switcher (same run). See type + markers.
7. Click **Extract**. See fields + jump to box.
8. **API Integration** → cURL submit+poll with `Authorization: Bearer <token>`. Copy.
9. **Back to Process**. Recent activity shows the run with processor + duration + Open.

### Journey B — Own file, no type picker (operator)

1. Process home. Do **not** pick a processor (or pick none).
2. Drop `04_extract_fields_and_table.pdf` on **Run intake**.
3. Confirm filename + bytes; SHA-256 after accept.
4. Submit → run canvas, “Classifying…”.
5. Stages fill: intake → parse → classify → extract → manifest.
6. If modeled: Extract lens populated. If recognized-only: Classify lens says review/onboard; Extract empty state is honest.

### Journey C — Split / mixed packet

1. **Split → Try sample** (`mixed_lc` or LC PDF).
2. Parent run: acceptance `SEGMENT_FAN_OUT`.
3. Detected documents: p1–2 invoice, p3–4 packing (example).
4. **Open child** → child run Extract lens.
5. Breadcrumb shows parent / child. Packets tab lists the packet.

### Journey D — Unknown type / review

1. Upload something that will not meet MIN_EVIDENCE.
2. Classify: UNKNOWN or AMBIGUOUS, not a fake type.
3. Extract did not run.
4. Needs attention + Review tab show the run.
5. Operator records reasoned decisions; originals preserved.

### Journey E — Fixture extract (old “invoice fixture”)

1. Samples → Commercial invoice fixture, **or** Extract → Try sample.
2. `POST /v1/playground/quick-run` `{sample_id:"commercial_invoice"}`.
3. Saved parse JSON path (fast, pinned). Extract fields appear.
4. Configuration shows pins (type digest, routing profile).

### Journey F — Registry as schema (not an editor)

1. Classify result → **Open registry** for `commercial_invoice`.
2. See modeled, fields, harness version, allowed profiles.
3. CTA: **Run extract sample for this type** if a fixture exists.
4. No “Add property”.

### Journey G — Recover from Runs

1. Runs tab. Filter Failed / Needs review. Search filename or run id.
2. Open. Same canvas. Failed still has Timeline + source artifact.
3. No Delete of audit rows.

---

## 10. Other pages (keep, but they must connect)

### Runs (P5)

One table for every processor. Columns: Run · Processor (parse/classify/split/extract **dominant lens**) · File or sample id · Type · Pages · Duration · Created · Status · Open.

Filters: All · In progress · Completed · Failed · Needs review. Search: run id, type, filename, sample id.

Row click = `#/runs/{id}`.

### Registry (P6)

List: type_id, display name, status (modeled/recognized), family, marker count, extract yes/no, Open.

Detail: markers, typical elements, harness fields, routing baseline, **Run sample** if fixture mapped.

Classify and Extract config link here. This **is** where “Browse registry” lives.

### Packets (P7)

List packets. Detail: documents, stages, findings (review candidates only), link to child runs. Stage execution button remains: advisory classify/split, never acceptance.

### Review (P8)

Queue of WAITING_REVIEW / PARKED / unknown / conflict. Open → run canvas lens=extract (or classify if no fields). Existing HITL form, reasons, receipts, boxes.

### Evaluate / Govern / Developer / Ledger

Keep behavior. Developer page lists the **four processor recipes** + event catalog (UX-8) mapping `PARSE_ARTIFACT_RECORDED`, `WORKER_SEGMENTATION_RECORDED`, `EXECUTION_COMPLETED`, review events. No key minting except **Mint token** in test.

---

## 11. API Integration modal (every processor)

Title: **API Integration**. Chip: Parse | Classify | Split | Extract | This run | Invoice fixture | Automatic intake.

Languages: cURL · Python · JavaScript. Copy per block.

Always two steps:

1. **Submit** (omit when context is an already-created run; show GET only).
2. **Poll** `GET /v1/playground/runs/{run_id}` until COMPLETED, WAITING_REVIEW, PARKED, FAILED.

| Context | Submit |
|---|---|
| Parse / Classify / Split / automatic intake | `POST /v1/intake` multipart `file` |
| Extract fixture | `POST /v1/playground/quick-run` JSON `{sample_id}` |
| Extract pinned override | `POST /v1/packages` + sector/type/version (document as developer override) |
| Advisory classify/split | `POST /v1/playground/packets/{packet_id}/documents/{id}/stage-execution` |
| This run | GET run, GET artifacts, GET events |

Headers in snippets: `Authorization: Bearer <token>`, `Idempotency-Key: <uuid>`. Host: `window.location.origin`. Never `api-key`, never remote prod hosts.

Notes: new idempotency key per submit; fan-out poll each child; review-required is a successful graph park, not HTTP 500.

---

## 12. Endpoints the UI is allowed to teach

From the build plan and live FastAPI surface:

| User action | Endpoint |
|---|---|
| Mint test token | `POST /v1/playground/dev-token` |
| Contract / samples | `GET /v1/playground/contract` |
| Automatic intake | `POST /v1/intake` |
| Quick sample | `POST /v1/playground/quick-run` |
| Pinned package | `POST /v1/packages` |
| Poll run | `GET /v1/playground/runs/{run_id}` and `GET /v1/runs/{run_id}` |
| Events | `GET /v1/runs/{run_id}/events` |
| Artifacts / pages | `GET /v1/playground/runs/{run_id}/artifacts/{id}`, `.../pages/{n}/image` |
| Registry | `GET /v1/playground/registry`, `.../registry/{type_id}` |
| Advisory stages | `POST /v1/playground/packets/{packet_id}/documents/{id}/stage-execution` |
| Packet inspect | `GET /v1/packets/{id}`, `.../documents`, `.../findings`, `.../events` |
| Review | `POST /v1/playground/runs/{id}/occurrences`, `.../occurrences/{id}/review`, `POST /v1/packages/{run_id}/review-decision` |

Do not teach `/v1/releases/{id}/transitions`, `/approval`, `/tripwires` in Studio chrome.

---

## 13. Empty, running, and failed states

| State | UI |
|---|---|
| No token | “Enter a bearer token to begin.” Mint if enabled. Process body disabled. |
| No runs | Activity: “No runs yet. Try a processor sample or drop a file.” |
| RUNNING | Stage bar amber; Result: “Working… parse is recorded when the sandbox returns.” Poll 3s. Run button disabled. Optional one-line coach: “Invoices and packing lists are common in this taxonomy.” |
| Parse failed | Parse lens error; Classify/Extract empty with “Parse did not record an artifact.” Timeline shows event. |
| UNKNOWN type | Classify populated; Extract empty honest; Review queue. |
| FAILED run | Red chip; Open still works; Timeline + source. |
| Fan-out parent | Split lens primary; Extract says “Open a child document.” |

---

## 14. Visual system

Tokens: navy `#0F2440`, primary `#174A7E`, teal `#0E9B8B`, amber review, red failed, page `#F3F5F8`. Primary buttons blue, not a third-party pink. Wordmark text: Iron Mountain IDP Studio.

CSP unchanged: `script-src 'self'`, no innerHTML, no inline styles, no localStorage, sessionStorage for token only, textContent rendering.

---

## 15. Samples contract (extend `_QUICK_SAMPLES`)

Map playground_uploads into `GET /v1/playground/contract` `quick_samples` with `processor` tags:

| id | processor | path |
|---|---|---|
| `parse_simple_invoice` | parse | `samples/playground_uploads/01_parse_simple_invoice.pdf` |
| `parse_multipage_report` | parse | `02_parse_multipage_report.pdf` |
| `parse_scanned_style` | parse | `03_parse_scanned_style.pdf` |
| `extract_fields_table` | extract | `04_extract_fields_and_table.pdf` |
| `extract_citations` | extract | `05_extract_citations.pdf` |
| `split_lc_packet` | split | `06_split_lc_packet.pdf` |
| `mixed_lc` | split | existing JSON fan-out |
| `commercial_invoice` | extract | domain fixture |
| `insurance_coi` | extract | domain fixture |

Excel samples (`07`, `08`) stay **out of v1 Studio cards** until an Excel parser is in the engine (plan out-of-scope). Do not advertise Parse Excel.

Fix `samples/playground_uploads/README.md` so it describes **Iron Mountain processor tests**, not a third-party dashboard.

---

## 16. Implementation slices (rebuild order)

Build against this design; do not leave the old four cards as the home row.

| ID | Slice | Done when |
|---|---|---|
| **D0** | Hash routes + run `?lens=` | Refresh keeps canvas |
| **D1** | Process home: four processor cards + Run intake strip + Samples + activity columns (file, pages, duration, processor) | Screenshot + static strings Parse/Classify/Split/Extract |
| **D2** | Quick-run IDs for playground_uploads PDFs | Try sample on Parse/Split/Extract works |
| **D3** | Run canvas switcher + per-lens Configuration/Result | Switching lens does not remint a run |
| **D4** | Parse lens: boxes + reading-order + parse JSON fetch | Invoice PDF shows elements |
| **D5** | Classify lens: disposition, scores, registry link, advisory candidates | UNKNOWN empty extract is honest |
| **D6** | Split lens: segment cards, Open child, packet link | mixed_lc fan-out |
| **D7** | Extract lens: fields, routing line, jump-to-box (existing HITL) | commercial_invoice |
| **D8** | API modal recipes per lens | Bearer only; forbidden-string tests |
| **D9** | Runs table: processor + file + pages; Registry CTAs from classify | Filters still work |
| **D10** | Developer event catalog; README sample copy | UX-8 |
| **D11** | Walkthrough video: Journey A + C | Narrated, no competitor names |

Acceptance: existing 48 tests stay green; add static UI assertions for processor card titles; CSP invariants unchanged.

---

## 17. Explicit non-goals (still)

- Billing, credits, hosted API keys, rotate-key chrome.
- Fetch-by-URL of arbitrary customer files.
- Live schema editor / add property.
- One-click promote, swap model, edit skill.
- Excel as a fifth processor until the engine parses xlsx.
- Deleting audit rows.
- Competitor names in UI, comments, or snippets.

---

## 18. Success metric for this design

A new developer can, without reading this document:

1. Name the four processors from the home row.
2. Run a sample for each.
3. See the **same PDF** while switching Parse → Classify → Split → Extract.
4. Explain, from the Classify lens, why a recognized-only type did not extract.
5. Copy a JWT submit+poll that matches the run they are looking at.
6. Find the invoice fixture and mixed packet **without** them occupying the processor row.
7. Open Registry when they want to know “what fields does commercial invoice have?”

If any of those fail in usability testing, the design is not done — even if the graph is correct.

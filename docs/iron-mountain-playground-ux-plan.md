# Iron Mountain IDP Studio — playground UX (final)

**Status:** implementation-ready specification · 2026-11-07  
**Product name in UI:** **Iron Mountain IDP Studio** (never a competitor brand).  
**Surfaces in scope:** `/playground` HTML, CSS, JS, and any strings returned for Studio copy.  
**Engine:** existing FastAPI playground (single JS bundle, strict CSP, `textContent` only).  
**Governance:** [`iron-mountain-studio-build-plan.md`](iron-mountain-studio-build-plan.md) remains the safety source of truth.

### Naming rule (mandatory)

Do **not** put competitor product names, domains, or trademarks in:

- Playground UI copy, titles, buttons, empty states, tooltips, comments in `playground.js` / `playground.css`
- API example snippets shown to operators
- Commit messages that describe UI strings

Study other document-AI consoles for **layout and interaction only**. Iron Mountain language: Process, Runs, Registry, Packets, Review, Evaluate, Govern, Developer, intake, pin, evidence, review-required.

---

## Product thesis

A developer on a laptop should:

1. Sign in once (JWT; test mode **Mint token**).
2. Drop a file **without picking sector or type**.
3. Watch **parse → classify → split → route → extract** as durable stages.
4. Open **the same run** as page + evidence, JSON result, timeline, and **copyable API** (cURL / Python / JavaScript).
5. Recover failures from a **job table** (status, duration, Open).
6. Browse **Registry** (registered types) instead of inventing a live schema in the browser.

Seamlessness is **fewer surprises**, not fewer safety clicks. Routing tiers, schemas, and models are **pinned**; Studio displays them and never offers a live “change model / change schema / change pipeline” control.

---

## What we adopt (interaction), what we refuse (product)

**Adopt**

- Home: four equal **Try it** cards + recent activity table.
- Work canvas: document on the left, **Configuration | Result | Timeline | API** on the right.
- Primary action in the header: **Run intake** / **Run** (disabled while running).
- **API Integration** overlay: numbered **submit → poll**, language tabs, Copy, snippets bound to **this** run or this sample.
- Jobs table: file, pages, duration, created, status, View.
- Processing **modes as a segmented list with one-line explanations**.
- Result: Preview / structured JSON; optional layout boxes on the page.
- Failure as a first-class row (status Failed, still openable).

**Refuse (must not appear in Studio)**

- Billing, credits, Stripe, page quotas, “buy credits”.
- Browser **API keys**, rotate-key chrome, `api-key` headers in snippets.
- Hosted URL fetch of arbitrary customer files (default off).
- Mutable **schema editor** that writes runtime contracts.
- One-click promote / swap model / edit skill.
- Webhook SaaS (Svix-style) as a required path; local event **catalog** is read-only.
- Competitor names, pink-brand chrome, copied assets.

Auth in snippets: `Authorization: Bearer <token>` and `Idempotency-Key`. Placeholder `<token>` never a real JWT.

---

## Information architecture

```text
Iron Mountain IDP Studio
├── Process     home: try cards, upload, recent, needs attention
├── Runs        unified job console (all processors in one table)
├── Registry    read-only types, harness, fields, allowed profiles
├── Packets     completeness + findings
├── Review      HITL, evidence, reasons
├── Evaluate    scorecards (existing)
├── Govern      candidates / releases (read-only until gates)
└── Developer   integration patterns, event catalog, pins
```

Local-only banner: **Processing stays on this machine.**

---

## Screens

### P1 — Process home

```text
┌ Iron Mountain IDP Studio · Process          [Local] [operator ▾] [Mint token]
│ Processing stays on this machine
├──────────────────────────────────────────────────────────────────────────
│ TRY LOCALLY
│ [ Intake PDF/image ] [ Invoice fixture ] [ Mixed packet ] [ Browse registry ]
│   Try it →              Try it →            Try it →         Browse →
├──────────────────────────────────────────────────────────────────────────
│ UPLOAD  drop PDF, PNG, JPEG, TIFF, or saved parse JSON
│         size limit · SHA-256 after accept · no type picker
├────────────────────────────┬─────────────────────────────────────────────
│ Recent runs                │ Needs attention
│ id · type · status · age   │ WAITING_REVIEW · unknown · parent fan-out
├────────────────────────────┴─────────────────────────────────────────────
│ ACTIVITY  Stage · File · Pages · Duration · Run at · Status · Open
└──────────────────────────────────────────────────────────────────────────
```

**Try cards (copy)**

| Card | Action |
|------|--------|
| Run intake | Focus dropzone; hint: PDF or image, automatic classify |
| Invoice fixture | `POST /v1/playground/quick-run` `commercial_invoice` |
| Mixed packet | quick-run `mixed_lc` (fan-out) |
| Browse registry | Open Registry tab |

**Do not** label cards Parse / Extract / Split as if they were separate SaaS products. They are **one pipeline**. Optional subtitle: “Parse, classify, split, and extract in one run.”

### P2 — Run canvas (after upload or Try)

**Header:** breadcrumb `Process / {short_run_id} / {type or Classifying…}` · status chip · **Copy run id** · **API** · **Run** (if re-queue is allowed; default: new idempotency key).

**Sub-tabs**

| Tab | Content |
|-----|---------|
| Workspace | Documents · page + boxes · field cards |
| Configuration | Pins, intake mode, **read-only routing tier** |
| Result | Acceptance, extraction JSON, parse JSON |
| Timeline | Durable events, stage records |
| API | Inline panel *or* **API Integration** dialog (P8) |

**Routing display (looks like a mode picker, is not one)**

```
Deterministic    Structured    Vision
Selected by policy for this field — not editable here.
invoice_number → structured · attempt 1
```

### P3 — Result / evidence

- Toggles: **Page** | **Parse JSON** | **Manifest**
- **Show evidence boxes** on/off
- Field card: value, proposed, bbox jump, descriptive confidence, routing line, review actions after policy requires them

### P4 — Segment cards (mixed uploads)

```
Detected documents
p1–2  commercial_invoice  0.94  [Open child]
p3–4  packing_list        0.91  [Open child]
p5    unknown             review required
```

### P5 — Runs (job console)

One table, filters: All · In progress · Completed · Failed · Needs review. Search by filename / run id.

Columns: Run id · File or sample · Detected type · Pages · Duration · Created · Status · **Open**.

No **Delete** of audit rows in v1 (archive later). Failed rows remain openable.

### P6 — Registry

69 types, modeled vs recognized, harness, fields, `allowed_model_profiles`. CTA: **Run fixture** (if pack has one). No “Add property” schema builder.

### P7 — Developer

JWT explanation; **Mint token** in test. Event catalog mapped to **our** event types. No key minting for remote SaaS.

### P8 — API Integration (from the API Request overlays)

Modal or full-width panel, title **API Integration**. Subtitle states the **current context** (e.g. “Invoice fixture”, “This run”, “Automatic intake”) — never a competitor mode name.

**Chrome**

- Language: **cURL** | **Python** | **JavaScript**
- Copy on each block
- Collapsible **Example response** and **Integration notes**

**Always two steps (developer loop)**

1. **Submit** — `POST` with file or quick-run id, `Authorization: Bearer <token>`, `Idempotency-Key: <uuid>`
2. **Poll** — `GET /v1/playground/runs/{run_id}` until `COMPLETED`, `WAITING_REVIEW`, or `FAILED`; sleep ~1s; stop on those terminals

**Three recipe variants (same modal, different body)**

| Context | Submit | Notes |
|---------|--------|--------|
| Automatic intake | `POST /v1/intake` multipart `file` | No sector/type fields |
| Quick fixture | `POST /v1/playground/quick-run` JSON `{ "sample_id": "commercial_invoice" }` | Server-owned samples |
| This completed run | Skip submit; show **GET run**, **GET artifact**, optional review POST | Bound to `run_id` |

**Do not** generate snippets that POST a JSON schema, `api-key`, `mode=agentic_*`, or remote `prod.visionapi…` hosts. Host is **this origin** (`window.location.origin` or `http://127.0.0.1:8000` in comments).

**Python / JS shape** (conceptual): `requests` or `fetch` + `FormData`; poll loop with timeout; print `status` and `run_id`. Use `textContent` in `<pre>` nodes; sanitise copied token as placeholder.

**Integration notes (copy)**

- Token is JWT, not an API key.
- Replays need a **new** idempotency key.
- Fan-out: parent run lists child `run_id`s; poll each.
- Review-required is success of the graph, not HTTP 500.

---

## Visual system

Tokens from the Studio plan: navy `#0F2440`, blue `#174A7E`, teal `#0E9B8B`, page `#F3F5F8`, amber review, red failed. Primary buttons **blue/teal**, not a third-party pink. Wordmark: **Iron Mountain IDP Studio**.

---

## Mapping: today’s Studio vs this plan

| Capability | On `main` now | This plan |
|------------|---------------|-----------|
| Upload-first intake | Yes | Keep; add Try cards |
| Quick samples | Yes | Promote to home cards |
| Registry | Yes | Keep |
| Run sub-tabs | Partial | Add Result JSON toggles, bbox toggle, breadcrumb |
| API examples | Developer tab | **P8 modal** on every run + Process |
| Runs table | Basic | Duration, search, Failed filter |
| Segment cards | Partial | Child-run links |
| Language-tab snippets | No | cURL / Python / JS |
| Billing / keys | Absent | Stay absent |

---

## Implementation slices (for `/goal`)

Execute in order. Each slice is one focused PR.

| ID | Slice | Done when |
|----|--------|-----------|
| **UX-1** | Process home: four Try cards, activity footer (stage, duration, Open) | DOM contract + screenshot |
| **UX-2** | Runs: search, status filter, duration column | Filter Needs review |
| **UX-3** | Run header: breadcrumb, copy run id, status chip | Manual smoke |
| **UX-4** | Result: Page / Parse JSON / Manifest; Show evidence boxes | Static UI test |
| **UX-5** | Segment cards → child runs | Fan-out already in API |
| **UX-6** | Field card: routing line + jump to box | HITL path still works |
| **UX-7** | **API Integration** dialog: cURL/Python/JS, submit+poll, Copy; JWT placeholders | Forbidden strings test (no `api-key`, no competitor names) |
| **UX-8** | Developer event catalog from server JSON | Read-only |

**Engineer checks every slice:** `rg -i` competitor names and `api-key` in `playground_static/`; existing CSP/static acceptance (`tenant_id` still banned in JS).

---

## Suggested `/goal` text (copy-paste)

```text
/goal Implement Iron Mountain IDP Studio playground UX slices UX-1 through UX-7
per docs/iron-mountain-playground-ux-plan.md. Product copy must say Iron Mountain
IDP Studio only. API Integration uses Bearer JWT and local /v1/intake,
/v1/playground/quick-run, and GET run poll. No billing, no API keys, no live
schema editor, no competitor names in playground UI or comments.
```

Start with **UX-1 + UX-7** if you want the “try it and copy the same call” loop first; **UX-2** if you want the jobs console first.

---

## Out of this goal

- Excel-specific parser UI
- Hosted webhooks product
- pdf.js in-browser (keep server page images)
- Modeling all recognized types
- Cloud deploy

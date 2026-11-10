# Drive UX alignment — final plan (goal-seek ready)

**Status:** **COMPLETE** — merged PRs #30–#31; plan closure docs and traceability on `main`. Authoritative checklist: [drive-ux-completion-checklist.md](drive-ux-completion-checklist.md). Goal-seek: [decisions/ux-alignment-goal-seek.md](decisions/ux-alignment-goal-seek.md).  
**Date:** 2026-11-09  
**Audience:** product goal-seek, then engineering execution  
**Drive roots:** [IDP 2027 Strategy](https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel) · [08 · PRD Story Screens](https://drive.google.com/drive/folders/14fMRaJTxLqmimOSNDsGK6LjaPmEh1Miy) · [09 · Self-Serve Playground](https://drive.google.com/drive/folders/17wfumxfKANoxGAAg7X0QMLCdvvuPwuLS)

---

## 1. Confirming your hypothesis (yes, with nuance)

**Your read is correct.** The repository prioritized, in order:

1. **Governed IDP engine** — durable runs, evidence, append-only review, labels, candidates, promotion, packets (Trade Finance vertical as proving path).  
2. **Playground + API surface** — local `/playground`, JWT auth, intake/quick-run, run canvas, integrate recipes (Epic 6 intent).  
3. **Vertical packets** — classification, split, LC-style packet workflows and comparisons (not a separate Drive “epic nav,” but core product).  

**What was explicitly deferred** matches Drive **2027 full product** scope: outcome pricing (Epic 4), SI partner program operations (Epic 7), attached review labor marketplace (Epic 8), redaction (9), forensics bake-off (10), and much of **self-serve commercial** chrome in folder 09 (credits, signup, API keys console, trust tier upsell).

**Nuance:** Drive screens were **not ignored** — they rank fifth in source-of-truth (`docs/drive-index.md`), and a prior pass mapped ~15 workflow patterns into the static UI (`STATUS.md`). The gap is **look-and-feel fidelity** and **end-to-end story walkthroughs**, not absence of intent.

---

## 2. Drive inventory (what exists)

### 2.1 Structure

| Location | Contents | Story / screen count (indexed) |
|----------|----------|--------------------------------|
| **08 · PRD Story Screens** | Epic 01–12 folders | **63** story folders; each typically has PNGs + `sequence.md` + `acceptance_map.csv` |
| **08 / 13 · v1 Single Screens** | Earlier flat PNG exports | **59** PNGs (likely superseded by per-story folders) |
| **09 · Self-Serve Playground** | `IDP Playground Prototype.html` + 8 PNGs | Epic 6 stories **6.2, 6.4–6.8** (commercial/self-serve variants) |
| **07 / 02 · Platform** (under Partner Program) | Partner-facing platform PNGs | Overlaps Epic 6.4–6.5, 7.1–7.5 |

### 2.2 Epics at a glance

| Epic | Theme | Stories (Drive) | Typical screen pattern |
|------|--------|-----------------|-------------------------|
| 01 | Review queue | 8 | Queue KPIs → workspace → correction → receipt |
| 02 | Router + verification | 7 | Router overview → decision record → config (gated) |
| 03 | Eval harness + corpus | 6 | Baseline run → progress → results / gate |
| 04 | Outcome pricing | 5 | Metering, rate card, buyer verify, contract clause |
| 05 | Version pinning | 5 | Source hash, provenance chain, replay, model pins |
| 06 | MCP + dev surface | 5 | API shape, MCP tools, SDK/docs, **playground**, API keys |
| 07 | SI partner network | 5 | Lighthouse tracker, term sheet, cohort, **sandbox scores**, deploy units |
| 08 | Review labor attached | 4 | Capacity, invoice, SLA queues, tenant-bound reviewers |
| 09 | Redaction module | 5 | Scope, recall, file-structure, regression, per-job report |
| 10 | Forensics bake-off | 4 | Vendor scoreboard, pass criteria, custody exit, authenticity in queue |
| 11 | Label flywheel | 5 | Consent → label → QC → recalibration gate → compounding proof |
| 12 | Plain-language rules | 4 | Compile rule → harness gate → consequence class → audit |

### 2.3 Authoritative visual spec for “look and feel”

The **richest token set** is in Drive **`IDP Playground Prototype.html`** (folder 09), not the repo CSS today:

- Tokens: `--navy`, `--primary`, `--teal`, `--amber`, `--red`, `--bg`, `--line`, tint backgrounds, field table, stage bar, doc overlay, state chips.  
- **Important:** That HTML is a **browser simulation** (credits, live keys, `auto_accepted` chips). Local Studio must **reuse visuals**, not **reuse lies** (see §6).

Repo `playground.css` already matches navy/blue/teal; amber/red and typography/spacing drift from the prototype.

---

## 3. Engine inventory (what must stay intact)

**Non-negotiable** (`CURSOR_HANDOFF.md`, `m5-playground-promotion-plan.md`, `iron-mountain-studio-build-plan.md`):

- Append-only review, corrections, labels, candidates, releases, routing decisions.  
- No UI path to mutate skills, cells, prompts, routes, or models in one click.  
- Promotion: multi-step admin APIs; shadow/canary without shadow authority.  
- Normal upload: **no sector/type picker**; automatic intake default.  
- Evidence-grounded occurrences; honest null confidence and missing-evidence states.  
- Stack: FastAPI-served static JS (**no new frontend build** unless a later goal-seek explicitly approves it).  
- **48+** acceptance tests remain green after every UX slice.

**Playground API surface already supports the core UX** (representative):

| Area | Endpoints (existing) |
|------|----------------------|
| Runs / canvas | `GET/POST` runs, quick-run, intake, pages/image, artifacts |
| Review | occurrences, review, review-context, reason-suggestion |
| Packets / vertical | packets, stage-execution, comparisons (via platform routes) |
| Types / registry | registry, idp-packages, rule-catalogs, tenant-document-types |
| Evaluate | evaluations, calibrations (platform) |
| Govern | learning-candidates, releases, promotion status, improvement-ledger, patterns |
| Dev | dev-token, contract, capabilities, integrate recipes in UI |

---

## 4. North star: one product, two personas, one journey spine

**Do not** expose “Epic 01…12” as primary navigation — that breaks the user mental model and splits the same run across unrelated menus.

**Do** keep **one consolidated Iron Mountain IDP Studio** IA (already planned):

```text
Process → Jobs (runs) → Packets → Review → Evaluate → Govern → Developer
         └────────────── same run_id threads all lenses ──────────────┘
```

**Personas** (both use the same run canvas):

| Persona | Primary Drive epics | Studio home |
|---------|---------------------|-------------|
| **Operator / reviewer** | 01, 08 (subset), 10.4 | Review + Jobs canvas |
| **Platform / ML owner** | 02, 03, 05, 11, 12 | Evaluate + Govern |
| **Integrator / partner engineer** | 06, 09 (subset), 7.4 (subset) | Process + Developer + Jobs canvas |
| **Commercial / SI program manager** | 04, 07 | **Parked** (preview or external portal later) |

**Unified journey spine** (must not break):

1. **Authenticate** (JWT mint — not self-serve signup).  
2. **Upload or sample** (Process / Playground lab).  
3. **Single run record** (Jobs canvas: Parse | Classify | Split | Extract lenses).  
4. **Exceptions → Review** (same run_id).  
5. **Packets** when multi-doc / Trade Finance (child runs linked).  
6. **Evaluate / Govern** read-only gates unless admin APIs invoked through existing flows.  
7. **Developer** panel shows **this run’s** poll + artifacts — not generic marketing snippets.

Any screen work that forks “a different run” or hides `run_id` breaks the spine — **push back**.

---

## 5. Epic disposition: build / adapt / park

Legend: **B** = Drive look-and-feel + story fidelity in v1 alignment wave; **A** = visual parity with honest substitutions; **P** = parked (preview card or doc link only).

| Epic | Disposition | Rationale |
|------|-------------|-----------|
| **01** Review queue | **B** | Engine has review + runs; KPIs partly client-derived |
| **02** Router | **A** | Decisions exist; “config change” UI = read-only + link to Govern |
| **03** Eval harness | **B** | Evaluations API exists; layout from Drive, no combined score |
| **04** Outcome pricing | **P** | No metering/billing in local Studio |
| **05** Version pinning | **B** | Pins, artifacts, audit — map to Govern + run detail |
| **06** MCP + dev | **B** (6.4 core) / **A** (6.1–6.3) / **P** (6.5 keys) | Playground + API modal; MCP marketing tab = docs-only |
| **07** SI partner | **P** (7.1–7.3, 7.5) / **A** (7.4) | 7.4 ≈ Evaluate baseline comparison in partner copy |
| **08** Review labor | **P** | No labor marketplace / invoicing |
| **09** Redaction | **P** | Module not in engine |
| **10** Forensics | **P** (10.1–10.3) / **A** (10.4) | Authenticity reason codes in queue if/when API exposes |
| **11** Label flywheel | **B** | Labels, candidates, releases — Govern presentation |
| **12** Plain-language rules | **A** | Rule catalogs exist; “compile English → config” not automated |

**Folder 09 self-serve extras:**

| Screen | Disposition |
|--------|-------------|
| Prototype layout (upload / ops / result / snippets) | **B** — adapt to JWT Studio, drop credits header |
| 6.5 signup, keys console | **P** — show “contract-gated keys” explainer + dev-token |
| 6.6 proof/trial, 6.7 credits, 6.8 guardrails | **P** or **A** as static copy cards on Developer |

**Vertical packets (Trade Finance):** not a Drive epic number, but **in scope B** under **Packets** + Split/Extract lenses (`samples/trade_finance`, packet comparisons).

---

## 6. Pushback and auto-correction rules

Use these when implementing or when goal-seek asks for “full Drive parity”:

| Drive shows | Local Studio must |
|-------------|-------------------|
| `auto_accepted` chip | Only if run policy + evidence rules allow; otherwise `pending_review` / `abstained` / server state |
| One-click promote / rollback | Read-only timeline + admin-only API elsewhere; multi-step |
| Credit meter / buy credits | Remove from chrome; optional footnote “outcome pricing is contract scope (Epic 4)” |
| `sk-live-…` in header | Never; Bearer JWT + mint |
| Self-serve 24h delete banner | Retention from **tenant policy API** or honest “local retention: configured in ops” |
| Partner lighthouse / cohort / term sheet | Link to Drive / future portal; no fake data |
| Combined quality score | Separate metric tiles only (`docs/scorecard-proposal.md`) |
| Epic-based left nav | Rejected — use §4 spine |
| Pixel-perfect PNG | **Story fidelity** over pixel match; live API numbers over synthetic 312 queue count |

---

## 7. Design system adoption (from Drive prototype)

**Phase 0 deliverable** (before story screens):

1. Port `:root` tokens from `IDP Playground Prototype.html` into `playground.css` (align amber/red to Drive: `#B7791F`, `#C83E4D`).  
2. Standardize components: `card`, `grid` (upload left / result right), `stagebar`, `fields` table, `state` chips, `chip`, `keybox`, `warn` banner, KPI tile row.  
3. Typography: `Segoe UI` stack as in prototype (fallback system-ui).  
4. Max content width ~1240px on Process/Developer; full width on Review queue tables.  
5. **Brand:** “Iron Mountain IDP Studio” / InSight DXP subline per prototype header — wordmark only until approved asset.

**Do not** commit Drive PNGs into git; link story folders in acceptance checklists.

---

## 8. Story-to-screen implementation map (v1 wave)

Backlog unit = **one Drive `sequence.md`**. Done = reviewer can replay steps with real APIs (synthetic numbers optional only where API has no aggregate).

### Wave 1 — Operator + integrator core (highest user value)

| Priority | Drive story | Studio route(s) | Engine deps |
|----------|-------------|-----------------|-------------|
| P0 | 6.4 Playground evidence | `#/process`, `#/jobs/{id}?lens=extract`, Developer modal | runs, artifacts, pages/image |
| P0 | 09 prototype flow | Same + 2-column layout | contract, quick-run, intake |
| P0 | 1.1 Source beside region | `#/review`, Jobs canvas HITL | occurrences, review, annotations |
| P1 | 1.2 Reason codes | Field cards + review | reason-suggestion, review-context |
| P1 | 1.4–1.5 Queue KPIs | `#/review` header | list_runs aggregates (optional thin API) |
| P1 | User journey A–D | `#/process` → jobs → review | intake, classify UNKNOWN |
| P1 | Packets / split | `#/packets`, lens=split | packet fan-out, comparisons |

### Wave 2 — Platform owner

| Priority | Drive story | Studio route(s) | Engine deps |
|----------|-------------|-----------------|-------------|
| P2 | 3.1 Baseline eval | `#/evaluate` | evaluations |
| P2 | 3.2 Four scores | Evaluate tiles | manifest metrics (name canonical four in copy deck) |
| P2 | 5.2 Provenance chain | Run detail + `#/govern` | artifacts, pins |
| P2 | 11.1–11.2 Consent + labels | Govern + review linkage | consent gates, labels |
| P2 | 11.4 Recalibration gate | Govern releases (read-only) | releases, freeze status |

### Wave 3 — Adapted / read-only

| Priority | Drive story | Treatment |
|----------|-------------|-----------|
| P3 | 2.1 Router overview | Run detail “routing” strip + Govern link |
| P3 | 6.2 MCP tools | Developer static tool list + “not hosted in local Studio” |
| P3 | 7.4 Harness scores | Evaluate “compare to baseline” copy for partner tenant |
| P3 | 12.1 Rule compile | Rule catalog browser; compile = future |

### Parked (preview only)

Epics **04, 07.1–7.3, 7.5, 08, 09-redaction, 10.1–10.3** — optional “2027 roadmap” drawer linking to Drive folders; **no interactive controls**.

---

## 9. Minimal API gaps (only if goal-seek demands Drive KPIs)

Prefer **client-side derivation** first (already used for queue elapsed wait).

| Gap | Drive need | Proposal |
|-----|------------|----------|
| Review queue KPIs | Epic 1.4–1.5 tiles | Extend `GET /v1/playground/runs` summary or dedicated `GET .../review-queue/metrics` |
| Reason chips on queue rows | Epic 1.2 table | Aggregate endpoint (avoid N+1) — noted in `STATUS.md` |
| SLA “at risk” | Epic 1.4 | **Do not fake** — show “SLA not configured locally” until policy exists |
| Retention verification ID | Epic 6.4 screen 3 | Surface retention policy record from ops API when present |

No new mutation endpoints for UX.

---

## 10. Execution phases (engineering, post goal-seek)

| Phase | Scope | Exit criterion |
|-------|--------|----------------|
| **0** | Design tokens + shell + 2-column Process | Matches prototype header/grid; 48 tests green |
| **1** | Stories 6.4 + 09 layout on real runs | Journey A + E in `iron-mountain-idp-user-journeys.md` |
| **2** | Epic 01 story set 1.1–1.3, 1.6–1.8 | `sequence.md` walkthrough recorded (screen recording) |
| **3** | Evaluate + Govern Drive layouts (03, 05, 11) | Admin read-only + existing promotion APIs |
| **4** | Packets vertical polish | Trade Finance mixed_lc demo matches Drive packet intent |
| **5** | Parked epic preview drawer | Links only; no misleading controls |

Each phase: one branch, local commit, full `verify_build_complete.py`, browser smoke on live Postgres.

---

## 11. Goal-seek worksheet (for you)

Tune targets; engineering implements the locked row.

| Knob | Conservative | Balanced (recommended) | Aggressive |
|------|--------------|------------------------|------------|
| **Epic coverage in v1** | Wave 1 only (01 partial + 06.4 + 09 layout) | Wave 1 + 2 | Waves 1–3 + all parked previews |
| **Visual fidelity** | Tokens + layout grid | + component parity with prototype | Pixel-close to PNGs |
| **Self-serve chrome** | Hidden | Explainers only (Epic 4/6.5) | Full mock ( **rejected** — breaks honesty) |
| **SI partner (Epic 7)** | Hidden | 7.4 evaluate copy only | Full partner portal (**new product**) |
| **Navigation** | Current tabs | + KPI strips per section | Epic sidebar (**rejected**) |
| **Frontend stack** | Static JS | Static JS | React build (**needs explicit approval**) |
| **Acceptance** | Manual story checklist | + 5 journey scripts | + per-story automated UI probes |

**Recommended balanced goal:**  
*“By milestone UX-1, a new user completes Journey A and Story 1.1 + 6.4 sequences on local Studio with Drive prototype look-and-feel, without forbidden controls, 48 tests green.”*

---

## 12. Success metrics

1. **Spine integrity:** One `run_id` from upload through review/API modal without dead ends.  
2. **Governance:** Zero new UI-callable shortcuts to promote, edit routes, or auto-accept without policy.  
3. **Honesty:** Every disabled control has a one-line reason (Epic reference + engine fact).  
4. **Drive traceability:** Each shipped screen links to Drive story folder + `acceptance_map.csv` row.  
5. **Regression:** Acceptance suite + CSP unchanged.

---

## 13. References in repo

- `docs/drive-index.md` — full epic/story links  
- `CURSOR_HANDOFF.md` — visual reference epics + safety  
- `docs/iron-mountain-studio-build-plan.md` — IA + palette  
- `docs/iron-mountain-idp-user-journeys.md` — journeys A–H  
- `docs/iron-mountain-idp-screen-inventory.md` — route hashes  
- `docs/iron-mountain-studio-playground-design.md` — processor/lens canvas (D0–D11)  
- `STATUS.md` — prior 15-item UI pass and deferrals  

---

## 14. Decision log (pre-filled for goal-seek)

| # | Decision | Resolution |
|---|----------|------------|
| D1 | Did we focus core IDP + packets + playground/API first? | **Yes** |
| D2 | Implement all 12 epic nav modules now? | **No** — consolidated Studio IA |
| D3 | Adopt Drive color/ layout from prototype HTML? | **Yes** — Phase 0 |
| D4 | SI partnership screens in local Studio? | **Park** except 7.4-style eval compare |
| D5 | Credits/keys/signup from folder 09? | **Park** — JWT + explainer copy |
| D6 | Break engine invariants for prettier UI? | **Never** |
| D7 | Source of truth for behavior | APIs + promotion plan > Drive PNG |

**After goal-seek:** record chosen column from §11 in `BUILD_LOG.md` and optionally add `docs/decisions/ux-alignment-goal-seek.md` with dated targets.

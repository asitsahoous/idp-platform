# Platform status — 2026-11-10 (strategy + engineering sync)

**Repo:** [asitsahoous/idp-platform](https://github.com/asitsahoous/idp-platform) · **Branch:** `main`  
**Drive strategy root:** [IDP 2027 Strategy](https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel)  
**Harness engineering:** [03 · IDP Agentic Harness](https://drive.google.com/drive/folders/1YBsXBxaFTxHN10x2KOD0pUb15mj-T3UP)  
**GitHub engineering mirror (this sync):** [04 · idp-platform engineering sync](https://drive.google.com/drive/folders/1566YOAiY9PAtOXmLRclCAXAF_G2Qa7FP)

## Executive summary

| Area | Status |
|------|--------|
| Governed IDP engine (LangGraph, pins, review, learning freeze) | **Complete on `main`** — 49/49 acceptance |
| Trade Finance vertical + UCP/ISBP discrepancy | **Merged** (PRs #25–#28) |
| Iron Mountain Studio / Drive UX alignment | **Complete** — waves 0–5 (PRs #30–#33) |
| E2E QA (automated + journeys A–E) | **Green** — `ui_smoke`, `journey_qa`, `verify_build_complete --full` |
| Parked (Drive epics 04, 06.5, 07–10) | **Not in local Studio** — roadmap drawer links only |

## Product — Studio (local operator playground)

- **Route model:** `#/process` · `#/playground/{lens}` · `#/jobs/{run_id}?lens=` · Types · Packets · Review · Evaluate · Govern · Integrate
- **Default intake:** `POST /v1/intake` (no sector/type picker); fixture override in collapsed drawer
- **Auth:** Bearer JWT; **Mint dev token** when `IDP_OIDC_TEST_MODE=true`
- **Governance invariants preserved:** no one-click promote/rollback, no API keys/credits UI, no `innerHTML`
- **Design tokens:** Drive prototype palette (`#0F2440`, `#174A7E`, `#0E9B8B`, `#B7791F`, `#C83E4D`)

## Engineering — verification (re-run anytime)

```bash
export IDP_ACCEPTANCE_MAINTENANCE_URL=postgresql:///postgres
export LANGGRAPH_STRICT_MSGPACK=true
uv run python scripts/verify_build_complete.py --full
uv run python scripts/ui_smoke.py --database-url postgresql:///idp_acceptance_<id> --screenshots /tmp/ui-smoke
uv run python scripts/journey_qa.py --database-url postgresql:///idp --worker-rounds 80
```

Live Studio:

```bash
export IDP_ENV=test IDP_OIDC_TEST_MODE=true \
  IDP_OIDC_HS256_TEST_KEY=acceptance-test-key-which-is-at-least-32-bytes \
  IDP_DATABASE_URL=postgresql:///idp
./scripts/demo_studio_local.sh          # terminal 1
uv run idp worker --poll-interval 2     # terminal 2
```

See [e2e-verification.md](e2e-verification.md) and [drive-ux-journey-scripts.md](drive-ux-journey-scripts.md).

## Docling / own-file intake

- PDF/image intake runs **Docling in a sandbox child** before queueing a run.
- Failures return **HTTP 422** with an actionable message (password-protected PDF, page limit, unsupported bytes).
- **Resume-style PDFs** may fail parsing; use `samples/playground_uploads/` fixtures to validate the stack.
- Parser timeout **180s** on cold hosts (model download).

## Merge record (2026-11-09 → 2026-11-10)

| PR | Summary |
|----|---------|
| #30–#31 | Drive UX Phase 0 + waves 3–5 |
| #32 | Plan closure, traceability, journeys |
| #33 | `ui_smoke` + `e2e-verification.md` |
| #34 | Cloud Agent port 8000 + `start-studio.sh` |
| #36 | Run intake UX (token gate, submitting state, worker hint) |
| #37 | Docling intake error clarity + timeout |
| #38 | `journey_qa.py` (journeys A–E) |

Stale PRs #18, #19, #29 **closed** (superseded by `main`).

## Strategy ↔ implementation traceability

| Drive asset | Local doc |
|-------------|-----------|
| [08 · PRD Story Screens](https://drive.google.com/drive/folders/14fMRaJTxLqmimOSNDsGK6LjaPmEh1Miy) | [drive-ux-screen-traceability.md](drive-ux-screen-traceability.md) |
| [09 · Self-Serve Playground](https://drive.google.com/drive/folders/17wfumxfKANoxGAAg7X0QMLCdvvuPwuLS) | `playground.js` / `playground.css`, [iron-mountain-studio-playground-design.md](iron-mountain-studio-playground-design.md) |
| [03 · Harness blueprint](https://drive.google.com/file/d/1NmZWD-BU7EjmDEdHQIj3Yk7d1xyOf1tJ/view) | `src/idp_platform/runtime/`, [architecture.md](architecture.md) |
| Goal-seek / alignment plan | [drive-ux-alignment-final-plan.md](drive-ux-alignment-final-plan.md), [drive-ux-completion-checklist.md](drive-ux-completion-checklist.md) |

## Required reading (engineering)

1. [CURSOR_HANDOFF.md](../CURSOR_HANDOFF.md) — invariants and verify commands  
2. [BUILD_COMPLETE.md](BUILD_COMPLETE.md) — CI gates  
3. [iron-mountain-studio-build-plan.md](iron-mountain-studio-build-plan.md) — intake/classify/split contract  
4. [drive-index.md](drive-index.md) — full Drive folder index  

## Parked scope (contract / 2027)

Not implemented in local Studio (links only in `roadmap2027Drawer()`):

- Epic 04 outcome pricing · Epic 06.5 self-serve keys · Epic 07 SI partner · Epic 08 review labor marketplace · Epic 09 redaction · Epic 10 forensics bake-off

---

*This document is the canonical **2026-11-10** sync point between GitHub `main` and Google Drive engineering mirrors. Update on each major integration wave.*

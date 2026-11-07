# Implementation closure — 2026-11-07

**Integration branch:** `origin/main` (see `git rev-parse HEAD` when verifying locally).

This document reconciles the Cursor completion plans (`IDP completion roadmap`, `M5 thread comprehension`, Iron Mountain Studio completion) with evidence on `main` after PRs [#3](https://github.com/asitsahoous/idp-platform/pull/3)–[#14](https://github.com/asitsahoous/idp-platform/pull/14).

## Automated gates (required for “build complete”)

| Gate | Evidence | Status |
|------|----------|--------|
| Strict PostgreSQL acceptance | `uv run python scripts/run_m0_acceptance.py` → **48** tests OK | **Closed** |
| Static + corpus + taxonomy | `uv run python scripts/verify_build_complete.py` | **Closed** |
| Full local verify | `verify_build_complete.py --full` | **Closed** when DB URL set |
| GitHub CI | `static` + `m0-acceptance` on `main` | **Closed** |

## IDP completion roadmap (plan phases)

| Phase | Scope | Status on `main` |
|-------|--------|------------------|
| **0** | `routing_profile` pin + acceptance green | **Done** (#3) |
| **1** | M5 seven-pillar loop (playground, HITL, patterns, promotion, rollout, ops, E2E learning) | **Done** in code + `test_m5_*` (48-suite) |
| **2** | Continual learning gaps (`DOCUMENT_TYPE`, improvement ledger, Ollama tier env, routing in UI) | **Done** (migrations 020–021, Ledger tab, registry) |
| **3** | Iron Mountain Studio (intake-first, shell, run workspace, developer surface) | **Done** core Modules 1–4 (#13, #14) |
| **4** | TF breadth, Docling/OIDC live drills, doc hygiene | **Partial** — see operator-only below |

## M5 thread (seven pillars)

| # | Pillar | Acceptance / code evidence |
|---|--------|----------------------------|
| 1 | Unified playground | `test_m5_playground.py`, `test_m5_playground_ui.py`, registry/quick-run (#14) |
| 2 | HITL workspace | `test_hitl_review_…`, resume control, bounded annotations |
| 3 | Pattern memory | `test_pattern_memory_…`, migration 015 |
| 4 | Promotion | `test_m5_promotion.py`, `promotion.py` |
| 5 | Safe rollout | shadow/canary/tripwires in promotion acceptance |
| 6 | Operations | `test_m5_ops.py`, `m5-operations.md`, Compose file validate |
| 7 | Final proof | `test_m5_learning_loop.py` in full suite |

**M5 local completion scope is acceptance-closed** on `main`. Iron Mountain Studio is **shipped as the product face** of the playground; it is no longer blocked on routing.

## Iron Mountain build-plan acceptance gates

| # | Gate | Status |
|---|------|--------|
| 1–2 | Automatic intake + mixed fan-out | Acceptance + worker tests |
| 3 | Unknown/low-confidence → review | Policy + tests (partial UX on confidence chips) |
| 4 | JWT-only authority | Middleware + static UI policy tests |
| 5 | Append-only corrections | HITL acceptance |
| 6 | Developer API examples | Developer tab + registry API views |
| 7 | Packet comparisons | M3/M3 acceptance |
| 8 | Promotion gates | M5 promotion acceptance |
| 9 | Strict Postgres + cross-tenant + … | **48/48**; UI smoke and live Compose are **operator** |

## Operator-only (explicitly not blocking closure)

| Item | Mechanism |
|------|-----------|
| Live Docker Compose + Ollama | `scripts/compose_up_smoke.sh` on a Docker host |
| ~762 Drive PDFs | `local-corpus/` + `scripts/run_sample_pack.py` (gitignored) |
| Real external OIDC/JWKS IdP | HS256 test mode in CI; JWKS drill manual |
| Headless UI smoke | `scripts/ui_smoke.py` + Chromium |
| PDF.js in-browser pages | Server-side page PNG path only (documented limit) |
| Evidence-less reviewable occurrences | DB constraint; UI shows exception state |

## Out of scope (product expansion)

- Full extraction packs for all ~63 recognized types (6 modeled today).
- Pixel-perfect Reducto/Unsiloed billing/keys/mutable pipelines.
- Post-M5 model fine-tune window (Gate C in learning-loop doc).

## Commands

```bash
./scripts/align-local-with-github.sh
uv run python scripts/verify_build_complete.py --full
```

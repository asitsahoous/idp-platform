# IDP completion checkpoint — 2026-11-07

Integration branch: `main` (PRs #3–#15; see `docs/BUILD_COMPLETE.md` and `docs/2026-11-07-implementation-closure.md`).

## Verified gates

| Gate | Evidence |
|------|----------|
| Strict acceptance | `uv run python scripts/run_m0_acceptance.py` → **48** tests OK |
| Trade Finance corpus | `samples/trade_finance/` + `scripts/verify_trade_finance_corpus.py` (CI `static`) |
| Compose stack | `scripts/validate_compose_stack.py` (CI); live drill: `scripts/compose_up_smoke.sh` |
| GitHub CI | `main` green after PR #3 routing fix and PR #4 completion merge |
| M5 playground + learning | Improvements ledger, `DOCUMENT_TYPE` SQL, playground HITL/routing/resume |
| Iron Mountain Studio shell | `/playground` branding, nav IA, three-pane run workspace, `POST /v1/intake`, Registry tab (#14) |
| Continual learning loop | Candidates → evaluation → promotion paths covered by `test_m5_learning_loop.py` |

## Local operations

- Compose stack: `docker-compose.yml` + `scripts/validate_compose_stack.py`
- Ollama tier tags: `IDP_OLLAMA_STRUCTURED_MODEL`, `IDP_OLLAMA_VISION_MODEL` → `resolve_ollama_model_tag`

## Remaining expansion (post-checkpoint)

- Operator-run PDF/image corpus under `local-corpus/` (see `docs/trade-finance-corpus-manifest.example.json` and `scripts/run_sample_pack.py`)
- Live Compose bring-up on a machine with Docker: `scripts/compose_up_smoke.sh` (skipped automatically when Docker is absent)

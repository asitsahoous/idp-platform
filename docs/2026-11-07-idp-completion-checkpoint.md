# IDP completion checkpoint — 2026-11-07

Integration branch: `main` (`d8ade1a` and later).

## Verified gates

| Gate | Evidence |
|------|----------|
| Strict acceptance | `uv run python scripts/run_m0_acceptance.py` → **45** tests OK |
| GitHub CI | `main` green after PR #3 routing fix and PR #4 completion merge |
| M5 playground + learning | Improvements ledger, `DOCUMENT_TYPE` SQL, playground HITL/routing/resume |
| Iron Mountain Studio shell | `/playground` branding, nav IA, three-pane run workspace, `POST /v1/intake` |
| Continual learning loop | Candidates → evaluation → promotion paths covered by `test_m5_learning_loop.py` |

## Local operations

- Compose stack: `docker-compose.yml` + `scripts/validate_compose_stack.py`
- Ollama tier tags: `IDP_OLLAMA_STRUCTURED_MODEL`, `IDP_OLLAMA_VISION_MODEL` → `resolve_ollama_model_tag`

## Remaining expansion (post-checkpoint)

- Worker-orchestrated classify/split for every binary upload path (not only intake classification)
- Git-ignored Trade Finance PDF corpus and accuracy manifests
- Live Compose bring-up drill on a Docker host (optional `docker compose up` smoke)

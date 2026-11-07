# Build complete — integration criteria

**Integration branch:** `origin/main`  
**Last verified integration SHA:** see `STATUS.md` → *Current integration*.

The completion roadmap for Iron Mountain Studio + M5 + governed learning is **closed on `main`**. Further work is product expansion (PDF corpus under `local-corpus/`, optional live Compose on a Docker host), not missing core gates.

## Required gates (automated)

| Gate | Command | CI |
|------|---------|-----|
| Static compile + compose file | `uv run python scripts/validate_compose_stack.py` | `static` job |
| Trade Finance corpus | `uv run python scripts/verify_trade_finance_corpus.py` | `static` job |
| Taxonomy markers (69 types) | `uv run python scripts/verify_taxonomy_markers.py` | `static` job |
| Strict acceptance (46 tests) | `uv run python scripts/run_m0_acceptance.py` | `m0-acceptance` job |

One-shot local check (static only):

```bash
uv run python scripts/verify_build_complete.py
```

Full local check (needs PostgreSQL maintenance URL):

```bash
export IDP_ACCEPTANCE_MAINTENANCE_URL=postgresql:///postgres   # adjust for your OS
uv run python scripts/verify_build_complete.py --full
```

Success prints: `BUILD_COMPLETE: all requested gates passed`

## GitHub alignment

```bash
./scripts/align-local-with-github.sh
```

`HEAD` must match `origin/main` with a clean working tree.

## Operator-only (not blocking “build complete”)

- `scripts/compose_up_smoke.sh` — when Docker is installed
- `scripts/run_sample_pack.py` — private PDF/image folders under `local-corpus/`

## Merge record (2026-11-07)

PRs merged to `main`: [#3](https://github.com/asitsahoous/idp-platform/pull/3) routing · [#4](https://github.com/asitsahoous/idp-platform/pull/4) Studio/learning · [#5](https://github.com/asitsahoous/idp-platform/pull/5) Ollama/compose validate · [#6](https://github.com/asitsahoous/idp-platform/pull/6) segment fan-out · [#7](https://github.com/asitsahoous/idp-platform/pull/7) LC packet · [#8](https://github.com/asitsahoous/idp-platform/pull/8) corpus CI

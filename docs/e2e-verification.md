# End-to-end verification (local)

## Prerequisites

- Python 3.13 + `uv sync --locked`
- PostgreSQL listening locally (`postgresql:///postgres` with a role that can `CREATEDB`)

## Automated gates

```bash
export IDP_ACCEPTANCE_MAINTENANCE_URL=postgresql:///postgres
export LANGGRAPH_STRICT_MSGPACK=true
uv run python scripts/verify_build_complete.py        # static + corpus
uv run python scripts/verify_build_complete.py --full # + 49 acceptance tests
```

## Studio samples (quick-run)

Use a fresh `idp_acceptance_*` database URL printed by `run_m0_acceptance.py`, or create one via the script above.

```bash
uv run python scripts/run_sample_pack.py \
  --samples samples/trade_finance \
  --database-url postgresql:///idp_acceptance_<id> \
  --report /tmp/sample-pack.json \
  --max-parses 2
```

Playground quick samples (`commercial_invoice`, `mixed_lc`, `parse_simple_invoice`) are exercised in acceptance tests and can be replayed via **Process** / **Mint dev token** when `IDP_OIDC_TEST_MODE=true`.

## Journey QA (API + worker)

With live API (`./scripts/demo_studio_local.sh`) and `uv run idp worker` running:

```bash
uv run python scripts/journey_qa.py --database-url postgresql:///idp --worker-rounds 80
```

Exercises journey scripts **A–E** from [drive-ux-journey-scripts.md](drive-ux-journey-scripts.md) via quick-run, intake, and Studio read APIs. Exit code `0` = all checks passed.

## Browser UI smoke

```bash
uv run python scripts/ui_smoke.py \
  --database-url postgresql:///idp_acceptance_<id> \
  --screenshots /tmp/idp-ui-smoke
```

Signs in through `/playground`, opens seeded JSON + PDF runs, checks provenance, PDF page render, and primary tabs (Packets, Evaluate, Govern, Integrate).

## Live stack (optional)

```bash
export IDP_ENV=test IDP_OIDC_TEST_MODE=true \
  IDP_OIDC_HS256_TEST_KEY=acceptance-test-key-which-is-at-least-32-bytes \
  IDP_DATABASE_URL=postgresql:///idp
./scripts/demo_studio_local.sh
# In a second terminal (required for Run intake / jobs to finish):
uv run idp worker --poll-interval 2
```

Open http://127.0.0.1:8000/playground and follow [drive-ux-journey-scripts.md](drive-ux-journey-scripts.md).

### Cloud Agent (port forwarding)

The API listens on **port 8000 inside the agent VM** (`0.0.0.0:8000`). Typing `http://localhost:8000` on your laptop only works **after** Cursor forwards that port from the agent.

1. Open this agent in the **Cursor desktop** Agents window (not only the web dashboard).
2. Click the **plug** icon → **Forwarded Ports**.
3. Add or select **8000**. Read the **local address** Cursor shows (it may be `localhost:8001` if 8000 is already in use on your machine).
4. Open that URL with path `/playground`, or use **Try Live** / the agent’s in-VM browser at `http://127.0.0.1:8000/playground`.

Repository `.cursor/environment.json` declares port **8000** so new environments auto-expose it after the next agent boot.

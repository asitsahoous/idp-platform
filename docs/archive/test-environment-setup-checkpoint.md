# Test Environment Setup Checkpoint

Status captured: 2026-11-06. Use this when standing up the app for testing on a
new machine (Windows or macOS). It records the current readiness state, what is
blocked and why, and the exact steps to reach a fully testable environment.

## Why this file exists

On the current Windows workstation we cannot install system dependencies
(no admin password), so Docker/PostgreSQL and Ollama setup are deferred. The
application code is complete and on `main`; only the local test environment is
pending. Follow the staged plan below on any machine where you have admin.

## Current readiness snapshot

| Component | State | Notes |
|---|---|---|
| Code / GitHub | Ready | `main` is the source of truth; clean tree |
| `uv` toolchain + `.venv` | Ready | Use `uv run ...` for everything |
| Core fixture/unit tests | Ready | `unittest`-based; no DB or model server needed |
| Platform-aware local model | Ready | macOS -> `qwen3.5:4b-mlx`, Windows/Linux -> `qwen3.5:4b`; override with `IDP_OLLAMA_MODEL` |
| Docling parsing sandbox | Ready | Degrades gracefully where POSIX rlimits are absent (Windows) |
| PostgreSQL | Blocked | Needed for the acceptance suite; requires Docker or a native server (admin) |
| Docker Desktop | Blocked | Not installed; needs admin on Windows |
| Ollama (local model) | Optional | Only for the local-model evaluation command, not the core pipeline |

## Key design facts

- The pipeline defaults to `IDP_MODEL_PROVIDER=fixture`. The entire extraction
  pipeline runs deterministically with **no model server**.
- Ollama is used only by the CLI `compare-fixture-local` evaluation path, and
  its output fails closed to `REVIEW_REQUIRED` without a verified calibration
  report. Ollama proves little about core correctness; set it up last.
- Acceptance tests require an **isolated** database whose name starts with
  `idp_acceptance_`, passed via `IDP_ACCEPTANCE_DATABASE_URL`.

## Staged plan to a fully testable environment

### Stage 1 - Fixture/unit tests (no installs, no admin)

Highest-value, fastest signal. Works on this machine too.

```
uv sync
uv run python -m unittest discover -s tests -p "test_*.py"
```

Run a single module during development, e.g.:

```
uv run python -m unittest tests.test_evaluation_scoring tests.test_packet_comparisons
```

### Stage 2 - PostgreSQL + acceptance suite (needs admin)

1. Install Docker Desktop (Windows/macOS) or a native PostgreSQL server.
2. Copy env template and set a password:
   - `deploy/compose.env.example` -> `.env` next to `docker-compose.yml`.
3. Start Postgres:
   ```
   docker compose up -d
   ```
4. Create an isolated acceptance database (name must start with `idp_acceptance_`):
   ```
   createdb idp_acceptance_local
   ```
   (or `docker compose exec` into the db container and `CREATE DATABASE idp_acceptance_local;`)
5. Point the acceptance suite at it and run:
   ```
   $env:IDP_ACCEPTANCE_DATABASE_URL = "postgresql://idp@localhost:5432/idp_acceptance_local?sslmode=disable"   # PowerShell
   # export IDP_ACCEPTANCE_DATABASE_URL=postgresql://idp@localhost:5432/idp_acceptance_local?sslmode=disable    # macOS/Linux
   uv run python -m unittest discover -s tests/acceptance -p "test_*.py"
   ```

### Stage 3 - Ollama local model (optional)

1. Install Ollama for the OS.
2. Pull the platform tag:
   - macOS: `ollama pull qwen3.5:4b-mlx`
   - Windows/Linux: `ollama pull qwen3.5:4b`
   - If that exact tag is unavailable in the registry, pull any compatible tag
     and set `IDP_OLLAMA_MODEL` in your local `.env` (no code change needed).
3. Confirm the server is reachable at `http://localhost:11434`.
4. Exercise the evaluation path via the `compare-fixture-local` CLI command.

## Cross-machine workflow

- `git pull` on each machine; `main` is the source of truth.
- Keep secrets out of the repo; use a local `.env` (see `.env.example`).
- See `docs/multi-editor-development.md` for the full multi-editor and
  cross-platform (Windows + macOS) protocol.

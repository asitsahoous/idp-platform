# Multi-Editor Development Protocol

This repository supports work from Codex, Cursor, VS Code, and other editors.
Every editor follows this file, `docs/README.md`, and `docs/learning-loop.md`. The older completion plan is archived at `docs/archive/application-completion-plan.md`.

## Start of a module

1. Fetch `origin/main` and inspect `STATUS.md`.
2. Select exactly one unchecked module; do not overlap graph/state/worker/
   persistence/migration ownership with another branch.
3. Create `codex/<milestone>-<scope>` from the approved parent branch.
4. Use a separate worktree, virtual environment, PostgreSQL database, and
   artifact root for that branch.
5. Read the affected contracts and pinned execution behavior before editing.

## Required module gate

1. Implement one coherent module only.
2. Run the module's approved verification checks.
3. Perform an independent review; core graph/state/routing/persistence work
   receives the highest-reasoning review.
4. Fix review findings and repeat verification when needed.
5. Commit with a focused message and push the branch.
6. Update `STATUS.md`, `BUILD_LOG.md`, and any affected plan/checkpoint.
7. Open or update a pull request; do not merge into `main` until the relevant
   milestone exit criteria are met.

## Dynamic model allocation

| Work | Allocation |
|---|---|
| Graph topology, state, routing, HITL, checkpoint and persistence safety | GPT-6.1 Sol, very high effort |
| Nodes, adapters, APIs, providers, infrastructure glue | GPT-6.1 Terra, high effort |
| Fixtures, manifests, boilerplate, mechanical commits | GPT-6 Luna, low effort |

## Cross-platform (Windows + macOS)

The codebase runs on both Windows and macOS (Apple Silicon). Honor these
platform differences so a checkout behaves the same on either machine.

1. **Toolchain.** Use `uv` on both. Run anything through `uv run ...`
   (e.g. `uv run python -m unittest ...`); do not rely on a bare `python`
   on PATH, especially on Windows.
2. **Local model (Ollama).** The model tag is auto-selected by platform:
   macOS uses the MLX build `qwen3.5:4b-mlx`; Windows/Linux use the portable
   GGUF tag `qwen3.5:4b`. Install Ollama per OS, `ollama pull` the tag for
   that machine, and override only with `IDP_OLLAMA_MODEL` when pinning a
   specific build. Ollama is optional: the default `IDP_MODEL_PROVIDER=fixture`
   runs the whole pipeline with no model server.
3. **PostgreSQL.** Acceptance tests need an isolated `idp_acceptance_*`
   database via `IDP_ACCEPTANCE_DATABASE_URL`. Use Docker Desktop
   (`docker compose up`) on either OS, or a native server; keep the artifact
   root and database per-branch as above.
4. **Parsing sandbox.** The Docling sandbox worker degrades gracefully where
   POSIX resource limits are unavailable (Windows), so parsing works on both.
5. **Line endings / paths.** Commit LF; let Git handle checkout. Never hardcode
   OS-specific path separators — use `pathlib.Path`.

## Prohibited shortcuts

- Do not directly commit incomplete feature work to `main`.
- Do not trust caller-provided tenant/reviewer/consent claims for remote use.
- Do not execute code from a domain pack.
- Do not change a pinned graph contract without advancing compatibility pins.
- Do not claim a fixture score is production accuracy.

# Multi-Editor Development Protocol

This repository supports work from Codex, Cursor, VS Code, and other editors.
Every editor follows this file and `docs/application-completion-plan.md`.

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

## Prohibited shortcuts

- Do not directly commit incomplete feature work to `main`.
- Do not trust caller-provided tenant/reviewer/consent claims for remote use.
- Do not execute code from a domain pack.
- Do not change a pinned graph contract without advancing compatibility pins.
- Do not claim a fixture score is production accuracy.

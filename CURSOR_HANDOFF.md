# Cursor handoff — local governed IDP

## Start here

```bash
git fetch origin
git switch codex/evaluation-runner
git pull --ff-only
uv sync
uv run python scripts/run_m0_acceptance.py
```

Checkpoint base commit: `c028cb7`; this handoff-plan update follows it.
Remote branch: `origin/codex/evaluation-runner`.
The branch is a linear integration stack containing all M3, parser,
evaluation, and M4 work. Do not start from `main`, which intentionally does
not contain the integration stack.

## What is complete

- Trade Finance lanes: Commercial Invoice, Packing List, Insurance Document,
  Certificate of Origin, and Letter-of-Credit packet comparisons.
- Sandboxed local Docling parser path; fixtures remain deterministic baseline.
- Immutable evaluation manifests, metrics, attempts, and local Ollama compare
  command (`idp fixture-compare-local <manifest>`).
- OIDC-shaped authentication, tenant/role enforcement, field review UI,
  append-only corrections/adjudications, labels, and draft datasets.

## Invariants — do not weaken

- Tenant, reviewer, consent, and permissions derive only from validated JWT
  claims; `X-Tenant-ID` and request bodies are not authorities.
- All evidence, corrections, adjudications, candidates, labels, and datasets
  are append-only. Runtime rules, prompts, routes, cells, skills, and models
  have no direct mutation endpoint.
- Unknown/ambiguous/failed/incomplete document stages never auto-accept.
- Packet comparison findings create review candidates only; they do not reject
  or accept a packet.
- Ollama is loopback-only. Uncalibrated local output is `REVIEW_REQUIRED` and
  has no decision authority.
- Never edit golden evaluation fixtures to make a test pass.

## Verification baseline

Run the strict suite with `uv run python scripts/run_m0_acceptance.py`.
The expected count is 30. Then run:

```bash
uv run python -m unittest -q \
  tests.test_auth tests.test_evaluation_scoring tests.test_docling_sandbox_parser \
  tests.test_packet_comparisons tests.test_free_text_handwriting_executors
```

The focused count is 23. The intentional worker pin-tamper scenario logs a
controlled error but passes its assertion.

## M5 continuation plan

Read `docs/m5-playground-promotion-plan.md` fully before making any change. It
defines the local operator/developer playground, page-evidence HITL workflow,
append-only harness memory, promotion control plane, operations, and acceptance
criteria.

Build in this order: playground → HITL annotation → pattern memory → promotion
gates → shadow/canary/rollback → operations/Compose. Treat the plan's safety
rules as non-negotiable.

Use a new `codex/` branch and worktree. Commit locally, review, then push only
with user approval. Do not merge or delete branches automatically.

## Claude Code continuation prompt

```text
Read CURSOR_HANDOFF.md and docs/m5-playground-promotion-plan.md completely.
Use codex/evaluation-runner as the base. Preserve all listed governance
invariants. Start M5 in a new codex/ worktree and implement one module at a
time. Do not make runtime rules, skills, cells, prompts, routes, or models
mutable through HITL, labels, datasets, candidates, or pattern memory. Run the
strict PostgreSQL suite and relevant focused tests before each local commit.
```

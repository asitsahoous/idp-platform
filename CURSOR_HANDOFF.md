# Cursor handoff — local governed IDP

## Start here

Use **`origin/main`** as the single integration branch. Historical `codex/*`
branches are milestone snapshots only; their code is already on `main`.

```bash
git fetch origin
git switch main
git pull --ff-only origin main
uv sync
uv run python scripts/run_m0_acceptance.py
uv run python scripts/verify_build_complete.py --full
```

**macOS Studio:** `docs/local-setup-mac.md` — `./scripts/setup_mac_local.sh` then
`./scripts/run_studio_mac.sh` (API + worker, one DB). Mint JWT: `uv run idp dev-token`
with test OIDC env vars from that doc.

Docs index: `docs/README.md` (open files on `main`).  
Walkthrough: `docs/learning-loop.md`.  
Build completion criteria: `docs/BUILD_COMPLETE.md`.  
Platform status snapshot (archived): `docs/archive/platform-status-2026-11-10.md`.  
E2E / journeys: `docs/e2e-verification.md`, `scripts/journey_qa.py`.

Optional: run `./scripts/align-local-with-github.sh` after clone or when
Codex/Cursor paths may have diverged (see `docs/archive/local-repo-reconciliation.md`).

Cloud Agent dev (Linux VM): `.cursor/cloud-install.sh` then
`.cursor/cloud-start.sh` (also wired in Cursor environment settings).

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
The expected count is **49** (PostgreSQL acceptance under `tests/acceptance/`). Then run:

```bash
uv run python -m unittest -q \
  tests.test_auth tests.test_evaluation_scoring tests.test_docling_sandbox_parser \
  tests.test_packet_comparisons tests.test_free_text_handwriting_executors
```

The focused count is 23. The intentional worker pin-tamper scenario logs a
controlled error but passes its assertion.

## Current release-health baseline

On 2026-11-10, the strict PostgreSQL acceptance suite is **49/49 OK** on
`main` (routing fix, Studio/intake, registry, segment fan-out, LC packet attach). See
`docs/archive/2026-11-07-implementation-closure.md` and `docs/archive/2026-11-07-idp-completion-checkpoint.md`.
CI `static` runs corpus + taxonomy verifiers; acceptance is `m0-acceptance`.

## Iron Mountain Studio continuation plan

Read `docs/iron-mountain-studio-build-plan.md` and
`docs/m5-evaluation-gates-promotion-ops.md` fully before making any change. The
Studio plan is the source of truth for automatic intake, classify/split,
operator/developer UX, reference-study boundaries, visual language, runtime
contracts, module order, and acceptance gates.

Build in this order: automatic intake/classify/split
→ Iron Mountain Studio shell and run workspace → review/developer surfaces
→ evaluation/governance integration → real-document/operations proving. Treat
the plan's safety rules as non-negotiable.

Use a new `codex/` branch and worktree. Commit locally, review, then push only
with user approval. Do not merge or delete branches automatically.

## Product-screen visual references (Google Drive)

Use the exported screen images as the authoritative visual and interaction
reference for the local M5 UI. A native Figma design file is not currently
available; the Drive holds editable architecture SVGs and screen exports.
Do not copy their visual layout blindly when it conflicts with the safety
invariants above.

- Review queue / HITL: <https://drive.google.com/drive/folders/1sGdqS8zoSufj23yvaYLhjgwCt9sE97qk>
- Router and verification: <https://drive.google.com/drive/folders/1SpPt9O9vl8yV4NPyz7TPChaQVcKDEsFc>
- Evaluation harness and corpus: <https://drive.google.com/drive/folders/1TXJTt9rp1AjLKbPy8Ug1IvRiR4imeX3e>
- Version pinning: <https://drive.google.com/drive/folders/1X7DBogctaAhOaigjzGP30GTy4Ww9R7B3>
- MCP / developer surface: <https://drive.google.com/drive/folders/1JBQxSjjPFUQifihU8D-gV2H1on9Tk-2T>
- Label flywheel: <https://drive.google.com/drive/folders/1FhIm5dhAZ1i81EsxbRAY1eCMoF1TYOJq>
- Self-serve playground: <https://drive.google.com/drive/folders/17wfumxfKANoxGAAg7X0QMLCdvvuPwuLS>
- Editable architecture import pack: <https://drive.google.com/drive/folders/1WcfVDKVFqXOjEX95V3pnVr9Dv0SRKAiB>

The screens are sufficient to implement and validate the user flows for
upload, run results, page/evidence review, correction and reason capture,
labels, evaluation, and candidate/promotion views. Use the M5 plan for
backend contracts and governance; use these images for interaction hierarchy
and visual composition.

## Claude Code continuation prompt

```text
Read CURSOR_HANDOFF.md and docs/iron-mountain-studio-build-plan.md completely.
Use origin/main as the base (not historical codex/* branches). Preserve all listed governance
invariants. Start a new codex/ worktree and implement one module at a time.
Normal upload is
automatic intake—not a sector/type selector. Do not make runtime rules, skills,
cells, prompts, routes, or models mutable through HITL, labels, datasets,
candidates, pattern memory, or Studio settings. Run strict PostgreSQL and
relevant focused tests before each local commit. Inspect the Drive and
Reducto/Unsiloed reference links only for UX inspiration; repository governance
contracts remain the source of truth for behavior and safety.
```

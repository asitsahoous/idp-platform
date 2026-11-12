# Complexity routing checkpoint — 2026-11-07

Date: 2026-11-07. Branch: `main`.
Pre-checkpoint HEAD: `fc6775465a0b829f1719fd7192034d1d16c066f9`
(`fc67754` docs: log 2026-11-07 review fixes).
At capture, local `main` and `origin/main` were identical at that SHA
with a clean working tree.

Path convention: existing checkpoints are `docs/*-checkpoint.md`
(for example `docs/test-environment-setup-checkpoint.md`).
`.gitignore` has a global `checkpoints/` rule (runtime store), so
`docs/checkpoints/` cannot be tracked.

## Build commits (verified with `git log --oneline`)

| SHA | Subject |
|---|---|
| `99fe542` | docs: add complexity-aware model routing design (ADR) |
| `ff1f33e` | feat: add complexity routing selector and type routing_profile |
| `40692ca` | feat(classification): cover remaining stack doctypes |
| `e7c0dd9` | feat: wire complexity routing allocator, escalation, and per-tier calibration |
| `dfc16e2` | fix(runtime): route parse artifacts and pin routing_profile |
| `f0c1c63` | fix(routing): rehydrate harness state and fail closed on calibration profile |
| `d979608` | fix(samples): align trade finance bill of lading samples with harness |
| `fc67754` | docs: log 2026-11-07 review fixes |

## Verified unit tests (2026-11-07)

Command (no acceptance/Postgres):

```
uv run python -m unittest tests.test_complexity_routing tests.test_evaluation_scoring tests.test_calibration_and_cost tests.test_element_harness_registry tests.test_table_derived_executors tests.test_commercial_invoice_fixture tests.test_packing_list_fixture tests.test_insurance_document_fixture tests.test_certificate_of_origin_fixture tests.test_free_text_handwriting_executors tests.test_checkbox_presence_executors tests.test_document_types tests.test_packet_comparisons tests.test_packet_stages tests.test_auth tests.test_oidc_jwks_and_compose
```

Result: **Ran 87 tests in 15.065s — OK**.

## Complexity routing state

- Every registered domain pack has `routing_profile.json` with
  `baseline_tier` 0 and `max_document_budget_units` 0
  (trade finance: bill of lading, commercial invoice, packing list,
  insurance document, certificate of origin; insurance: certificate
  of insurance). `RoutingProfile` defaults match.
- `route()` in `src/idp_platform/evaluation/routing.py` is a pure
  selector. It does not consult calibration and never grants
  acceptance authority.
- `route_with_calibration()` remains the terminal trust gate
  (`fixture` / `CALIBRATED_OLLAMA` / `REVIEW_REQUIRED`).
- Escalation is one tier per step (`baseline_tier + max(1, attempt_number - 1)`),
  clipped to the unit allow-list and remaining budget.
- Derived / `deterministic-only` units never escalate to a model.
- Calibration fails closed on `model_profile`:
  `verify_calibration` returns `calibration_profile_mismatch` when a
  requested profile does not match the report.

## Known gaps (not done)

- Postgres acceptance suite was not run here (needs admin/Docker).
- Live Ollama was not verified end-to-end.
- `OllamaModelGateway.invoke` always posts `self.model`; it echoes
  `request.model_profile` on the response but does not map Tier 1 vs
  Tier 2 to different Ollama tags, so both call the same tag.
- `DoclingSandboxParser` / `docling_sandbox_worker` emit one
  `text_block` over a placeholder 1000x1400 page and no `scan_signals`.
- `CandidateKind.DOCUMENT_TYPE` exists in Python, but
  `009_learning_candidates.sql` CHECKs only
  `ELEMENT_SKILL` / `TYPE_ELEMENT_CELL`. No migration yet.
- `scripts/ui_smoke.py` hardcodes Edge/Chrome paths.
- `d979608` regenerated 25 sample files (`manifest.json` plus 24 JSON
  samples), including packing list, commercial invoice, insurance,
  and certificate of origin — not only bills of lading.
- Per-element complexity decisions live on `PipelineState` /
  harness / output manifests. SQL `routing_decisions` is the
  release canary/shadow ledger, not a per-element complexity table.
- Playground does not render routing decisions.
- Playground has field-level “Record decision”; there is no UI
  button for package-level `WAITING_REVIEW` resume.

## Environment

- This capture: Windows, no admin; Postgres/Docker not set up.
- Mac/target machine setup: `docs/test-environment-setup-checkpoint.md`
  and `docs/multi-editor-development.md`.

## Next steps (priority)

1. Run the Postgres acceptance suite on a machine with Docker/admin.
2. Map Ollama model tags per `model_profile` (Tier 1 vs Tier 2).
3. Add a `DOCUMENT_TYPE` learning-candidate SQL migration.
4. Map Docling layout to real page geometry plus `scan_signals`.
5. Make `ui_smoke.py` cross-platform (drop hardcoded browser paths).
6. Surface routing decisions in the playground.

# Documentation

This folder is the GitHub copy of platform documentation. Open files from **`main`**, not from a deleted feature branch. If GitHub shows `404 - page not found` with a `cursor/...` branch in the URL, switch the branch dropdown to `main` or use the links below.

**Start here if you are explaining the platform to others:** [learning-loop.md](learning-loop.md)

The IDP **portfolio** strategy is Adoption / IP / Trust. This GitHub project implements **verticalized IDP** and the **continual learning loop** (IP pillar). See [idp-portfolio-strategy.md](idp-portfolio-strategy.md).

## Canonical documents (current)

| Topic | File |
|---|---|
| Portfolio three pillars vs this repo | [idp-portfolio-strategy.md](idp-portfolio-strategy.md) |
| Drive strategy editions (mirrors) | [strategy/README.md](strategy/README.md) |
| Simple walkthrough, architecture diagram, skill/SQL rebuild catalog | [learning-loop.md](learning-loop.md) |
| Runtime architecture (M0/M1 path) | [architecture.md](architecture.md) |
| Mac / local Studio setup | [local-setup-mac.md](local-setup-mac.md) |
| Backup and restore | [local-backup-restore.md](local-backup-restore.md) |
| Build and acceptance gates | [BUILD_COMPLETE.md](BUILD_COMPLETE.md) |
| E2E journeys and UI smoke | [e2e-verification.md](e2e-verification.md) |
| Document type taxonomy | [document-type-taxonomy.md](document-type-taxonomy.md) |
| Model hosts | [model-providers.md](model-providers.md) |
| Reasoning allocation | [model-reasoning-allocation.md](model-reasoning-allocation.md) |
| Routing complexity | [model-routing-complexity.md](model-routing-complexity.md) |
| LC / discrepancy rules | [rule-catalog-and-discrepancy-engine.md](rule-catalog-and-discrepancy-engine.md) |
| EPIC-3.3 cross-domain & cross-document index | [epic-3-3-cross-domain-index.md](epic-3-3-cross-domain-index.md) |
| Google Drive source index | [drive-index.md](drive-index.md) |
| Drive → GitHub derived map | [drive-derived.md](drive-derived.md) |
| Standing contracts (report, domain pack, packet proof, forensic signal) | [standing-contracts.md](standing-contracts.md) |
| Four-score evaluation grouping | [evaluation-scorecard.md](evaluation-scorecard.md) |
| Drive ↔ GitHub sync | [github-engineering-sync-manifest.md](github-engineering-sync-manifest.md) |
| Shareable HTML / Word master guide | [IDP_Continual_Learning_Master_Guide.html](IDP_Continual_Learning_Master_Guide.html), [IDP_Continual_Learning_Master_Guide.docx](IDP_Continual_Learning_Master_Guide.docx) |

The HTML/Word guides are exports. If they disagree with `learning-loop.md`, trust `learning-loop.md` and the phase pages.

## Phases (one file per milestone)

Each page starts with a plain-language summary, then gates, skills, schemas, and the code that used to live in separate increment notes.

| Phase | Spec |
|---|---|
| M0 Durable execution | [m0-durable-execution-foundation.md](m0-durable-execution-foundation.md) |
| M1 Vertical slice + evidence | [m1-vertical-slice-baseline.md](m1-vertical-slice-baseline.md) |
| M2 Element harness + executors | [m2-element-harness-attribution.md](m2-element-harness-attribution.md) |
| M3 Packets, stages, HTTP | [m3-packet-classification-segmentation.md](m3-packet-classification-segmentation.md) |
| M4 Review, labels, candidates, OIDC | [m4-adjudication-flywheel-candidates.md](m4-adjudication-flywheel-candidates.md) |
| M5 Evaluation, promotion, playground, ops | [m5-evaluation-gates-promotion-ops.md](m5-evaluation-gates-promotion-ops.md) |

Merged increment filenames (do not recreate): `m2-table-derived-executors.md`, `m2-checkbox-presence-executors.md`, `m2-free-text-handwriting-executors.md`, `m3-stage-records.md`, `m4-field-review.md`, `m4-label-datasets.md`, `m4-candidate-foundation.md`, `m4-oidc-authorization.md`, `m5-operations.md`, `m5-playground-promotion-plan.md`.

## Studio / product

| Topic | File |
|---|---|
| Studio product | [iron-mountain-idp-studio-product.md](iron-mountain-idp-studio-product.md) |
| Playground design | [iron-mountain-studio-playground-design.md](iron-mountain-studio-playground-design.md) |
| Build plan | [iron-mountain-studio-build-plan.md](iron-mountain-studio-build-plan.md) |
| User journeys | [iron-mountain-idp-user-journeys.md](iron-mountain-idp-user-journeys.md) |
| Screen inventory | [iron-mountain-idp-screen-inventory.md](iron-mountain-idp-screen-inventory.md) |
| Copy deck | [iron-mountain-idp-copy-deck.md](iron-mountain-idp-copy-deck.md) |
| API recipes | [iron-mountain-idp-api-recipes.md](iron-mountain-idp-api-recipes.md) |
| Playground lab | [iron-mountain-idp-playground-lab.md](iron-mountain-idp-playground-lab.md) |
| Samples map | [iron-mountain-idp-samples-map.md](iron-mountain-idp-samples-map.md) |
| Screen traceability | [drive-ux-screen-traceability.md](drive-ux-screen-traceability.md) |
| Journey scripts A–E | [drive-ux-journey-scripts.md](drive-ux-journey-scripts.md) |

## Trade finance samples

| Topic | File |
|---|---|
| Package | [trade-finance-idp-package.md](trade-finance-idp-package.md) |
| Sample stack | [trade-finance-sample-stack.md](trade-finance-sample-stack.md) |
| Sample report | [trade-finance-sample-report.md](trade-finance-sample-report.md) |
| Corpus example | [trade-finance-corpus-manifest.example.json](trade-finance-corpus-manifest.example.json) |

## Working conventions

- [git-workflow.md](git-workflow.md)
- [multi-editor-development.md](multi-editor-development.md)
- [decisions/ux-alignment-goal-seek.md](decisions/ux-alignment-goal-seek.md)
- [decisions/idp-three-pillars-mapping.md](decisions/idp-three-pillars-mapping.md)

## Archive

Dated checkpoints, superseded plans, and one-time audits live in [archive/](archive/README.md). Do not treat those as current status.

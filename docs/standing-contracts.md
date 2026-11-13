# Standing contracts (derived)

**Drive source:** [Standing Contracts (markdown source)](https://drive.google.com/file/d/1nWy5XkUukD4B5-kGd0O9b5iHG6irE3r8/view) in **03 · IDP Agentic Harness** (modified 2026-11-05).  
**Runtime source of truth:** GitHub `main`. This page is the engineering extract. If Drive and this file disagree, follow the [source hierarchy](drive-derived.md#source-hierarchy) and then the code.

Four contracts the harness depends on: the customer improvement report, the domain pack artifact, packet proof status, and the forensic signal record.

## 1. Customer improvement report

The improvement ledger is the internal record (`src/idp_platform/storage/improvement_ledger.py`). The customer report is the client rendering of the account-level reconciliation from that ledger.

- **Grain.** One row per document type per cycle. A cycle is one calendar month per deployment unless the contract declares a longer cycle; the cycle length is part of the report header.
- **Always separate.** Auto-accepted packages and human-accepted packages are reported separately. Their sum is never presented as the straight-through rate.
- **Package STP.** Auto-accepted packages divided by packages received, on the supported-workload denominator. A full-portfolio figure may appear in the same row, labeled.
- **Attribution.** Movement between cycles is attributed to exactly three sources: platform learning (promoted Iron Mountain changes), supplier change (vendor model/price), and document mix. Movement that meets none of the three tests is **unattributed**. Forcing the split to sum to the platform's credit is a reporting defect.
- **Baseline.** No improvement figure is published for a document type before its baseline window closes.
- **Source.** Every figure traces to a ledger row or a run record. The report generator must not recompute from raw runs independently of the ledger.

## 2. Domain pack artifact

A domain pack is the platform's codified knowledge for one business domain. Trade finance is the first pack (`src/idp_platform/domains/trade_finance/`).

Expected layout under `domains/<domain-id>/`:

- `manifest.json` — identity and version (`pack_id`, `version`, `domain`, `served_types`, `owner`, `dependencies`, `effective_from`, `supersedes`)
- `gazetteers/` — named entity lists with source and refresh date
- `code_tables/` — versioned code tables (UN/LOCODE, currency, country, document type codes)
- `definitions.md` — domain vocabulary
- `CHANGELOG.md` — every change, its candidate record, and its gate result

A run pins the domain pack version in execution context. Pack updates never affect a run in flight. A pack holds no tenant data, no customer documents, and no type-specific extraction logic.

## 3. Packet proof-status registry

The three vertical packets carry one of three proof states. The state governs what may be said internally and to customers.

| State | Entry criteria | Language allowed | Language barred |
|---|---|---|---|
| **Designed** | Packet note exists with document universe, manifest, rule families, and route map | "designed" | any performance or readiness claim |
| **Pilot-ready** | Named buyer or sponsor; baseline designed on buyer volumes; first schema packs frozen at v1; expected-document manifest agreed | "ready to baseline with [buyer class]" | improvement, accuracy, or STP figures |
| **Production-validated** | Baseline closed; at least one full production cycle; exception ceiling from measured data; ledger holds at least two cycles for lead types | measured figures from the ledger, with cycles named | claiming excellence without ledger evidence |

**Current registry (Drive, 2026-11-04; not advanced by this repo):**

| Packet | State | Evidence |
|---|---|---|
| Trade Finance | Designed | Packet note; Bill of Lading is the first schema pack in code |
| Tax | Designed | Packet note; sequences behind trade |
| Claims | Designed | Packet note; sequences behind trade |

## 4. Forensic signal record

A partner forensic screening result enters as a signal on a review queue item. It can open and inform human review. It **cannot** write an acceptance state, a discrepancy finding, or a verdict.

Required fields: `signal_id`, `package_id`, `document_id`, page/region when supplied, `provider`, `provider_model_version`, `score` (native scale, unmodified), `received_at`, run/context ids, `state` (`open` / `confirmed` / `dismissed`), `disposition` with reviewer identity.

Rules:

- The signal is evidence on the queue item, not an input to rollup, routing thresholds, or calibration.
- No signal state transition changes acceptance. Acceptance writers remain the rollup and the reviewer's decision.
- Records exist only for providers that passed the Epic 10 blind bake-off. An ungated provider has no integration.

See also [rule-catalog-and-discrepancy-engine.md](rule-catalog-and-discrepancy-engine.md) for discrepancy findings (a different object).

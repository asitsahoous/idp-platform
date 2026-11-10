# Document-Type Taxonomy & New-Type Learning

This document describes how the platform recognizes document types, which types it can
fully extract today, and how a *new* document type gets learned without a code change to
the classifier.

## Why this exists

The Trade Finance corpus (the 762-PDF scanned stack) contains ~60 distinct document types.
Only a handful have full extraction packs. We need two guarantees:

1. **Every type in the stack is classified correctly** — never silently mis-routed.
2. **Any future type** (one we have not seen) can be detected, proposed, reviewed, and
   turned into a learnable pack through the governed learning loop — not a hot-fix.

## The single source of truth

`src/idp_platform/domains/document_types.py` is the canonical taxonomy registry. Each entry
is a `DocumentTypeProfile`:

```
type_id            stable snake_case id (also the pack directory name)
display_name       human label
sector_id          owning sector (trade_finance / insurance)
status             "modeled" | "recognized"
markers            classification phrases (verbatim-stable; feed the classifier)
aliases            alternate names seen in the wild
typical_elements   expected element kinds (Text, Table, Presence, ...)
family             grouping for docs/reporting
```

- **modeled** — has a registered extraction pack in `domains/<sector>/<type>/v1` and a
  binding in `domains/registry.py`. The pipeline extracts structured fields.
- **recognized** — classifiable (markers are live) but has **no** extraction pack yet.
  It routes to review/onboarding instead of extraction.

The classifier no longer hard-codes its marker table. `packet_stages.MARKERS` is built from
`classification_markers()`, so adding a profile to the registry immediately makes that type
classifiable (`CLASSIFIER_VERSION = "marker-rules/2"`).

## Current coverage

69 types across both sectors: **6 modeled**, **63 recognized-only**.

A later Trade Finance stack audit left **0 unmapped labels** except email/fax transmittals, which are now handled as family `transmittal` (`email_copy`, `fax_copy`).

| modeled (full extraction) | family |
| --- | --- |
| commercial_invoice | commercial |
| bill_of_lading | transport |
| packing_list | packing |
| certificate_of_origin | origin |
| insurance_document | insurance |
| certificate_of_insurance | insurance |

Recognized-only types span families: credit (documentary_credit, lc_application, lc_amendment,
swift_message), transport (air/house/master waybills, delivery_order, delivery_note,
charter_party, FCR, CMR, courier_receipt, master_bill_of_lading), guarantee
(bank/performance/payment/advance/retention/shipping guarantees, bid_tender_guarantee,
letter_of_indemnity), quality (certificate_of_analysis/quality/quantity/weight,
inspection_certificate, SGS, test_certificate), health (phytosanitary, fumigation,
veterinary, IPPC, CITES, non_wood), customs (import/export cargo declarations,
transit/transfer/flight manifests, dangerous_goods_declaration), origin (EUR.1, A.TR),
shipment (shipment_advice, beneficiary/acceptance/shipping-agent certificates, cover_letter,
draft_survey_report, time_sheet, tender_document), commercial (proforma_invoice, credit_note,
debit_note, bill_of_exchange, terms_and_conditions), and transmittal (email_copy, fax_copy).

Run `uv run python -c "from idp_platform.domains.document_types import all_document_types as a; [print(p.type_id, p.status) for p in a()]"` for the live list.

## Learning a brand-new type (not yet in the registry)

When a document matches **no** profile with enough evidence, the classifier returns
`AMBIGUOUS`/`UNKNOWN`. `propose_document_type(parse_artifact, classification)` then emits an
onboarding proposal capturing:

- `observed_element_kinds` — the platform element vocabulary present (Text, Table,
  Presence, CheckboxMarks, Handwriting, FreeText, Derived, KeyValue)
- `salient_terms` — candidate marker phrases mined from the page text
- `competing_candidates` — nearest known types and their scores

Studio records `TYPE_ONBOARDING_PROPOSED` plus `BEST_EFFORT_EXTRACTION_RECORDED` with
`proposed_fields` (LLM when Ollama is on, otherwise label/value mining). A reviewer
confirms the type **and** the field list (`POST /v1/playground/runs/{run_id}/onboarding/decision`).
That writes a **tenant** document type (`tenant_document_types`) with markers and a draft
declarative schema. Later uploads for that tenant classify as the new type and extract
against the confirmed fields. This does **not** edit platform `_PROFILES`.

Platform promotion remains a reviewed pack + `_BINDINGS` change. The CLI below exports a
skeleton for that later step.

### From approved proposal to a learnable pack

Once a human approves a proposal, scaffold a pack skeleton:

```
uv run python scripts/scaffold_document_type.py \
  --type-id warehouse_receipt \
  --display-name "Warehouse Receipt" \
  --from-proposal onboarding/warehouse_receipt/CANDIDATE.json \
  --out onboarding
```

This writes `onboarding/<sector>/<type>/v1/` with `schema.json`, `element_contract.json`,
`retry_policy.json`, `cells/*.json` stubs (one per observed element kind), `SKILL.md`,
`README.md`, and `CANDIDATE.json`. It **does not** register a binding — the type stays
classify/recognized-only until the pack is filled in, fixtures pass, and a binding is added
to `domains/registry.py`. At that point the profile's `status` flips to `modeled`.

The scaffold is deliberately the *only* step that is semi-automated; authoring the cell
guidance and approving evidence remains a reviewed, governed activity.

## Adding a recognized-only profile (classification only)

To make a newly observed type classifiable without waiting for the full loop, add a
`DocumentTypeProfile(..., status="recognized")` to `_PROFILES` in `document_types.py` with
2+ stable markers. It becomes live immediately; no classifier code changes.

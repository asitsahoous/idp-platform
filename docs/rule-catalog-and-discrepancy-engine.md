# Rule catalog and cross-document discrepancy engine

Domain-specific IDP is more than per-document extraction. A **sector rulebook**
(UCP 600 / ISBP for trade finance, coding guidelines for clinical, etc.) defines
**cross-document checks** that examiners run after fields are grounded.

This document describes how that layer fits the platform and how to add new sectors.

## Mental model

| Layer | Responsibility | Sector-specific? |
| --- | --- | --- |
| Parse / classify / split | Artifact and routing | Taxonomy profiles |
| Extract (harness) | Grounded fields + regions | Per `document_type` pack |
| **Rule catalog** | Declarative check definitions + standard citations | Per `rulebook_id` |
| **Discrepancy engine** | Deterministic evaluation; dual-sided evidence | Generic interpreter |
| Packet manifest | Which documents + **which rules are enabled** for this use case | Per `packet_type_id` |

The harness engineering brief’s **cross-document checks** and **discrepancy engine**
are this stack: every conflict is a **review candidate**, never an automatic
payment rejection. Each finding carries **both normalized values and source regions**
from the underlying extraction manifests.

## Architecture

```text
domains/rule_catalogs/<sector>/<rulebook_id>/catalog.json   ← pin + digest (like type snapshots)
domains/<sector>/<packet_type>/v1/packet_manifest.json      ← selects rulebook + rule subset
rules/registry.py                                           ← resolve_rule_catalog()
rules/engine.py                                             ← evaluate_rulebook_rules()
packets/comparisons.py                                      ← sector entrypoints (thin)
POST /v1/packets/{id}/comparisons                           ← run after packet COMPLETE
```

### Rule catalog (`catalog.json`)

- **`rulebook_id`**, **`sector_id`**, **`version`**, display metadata.
- **`standards[]`**: bibliographic pins (e.g. UCP 600, ISBP 821) — citations only,
  not full copyrighted text.
- **`rules[]`**: each rule has:
  - `rule_id`, `version`, `title`, `standard_refs`, `depends_on`
  - `check`: small declarative AST (`eq`, `decimal_eq`, `and`, `insurance_min_percent`, …)
  - `executable`: `false` when required fields or document types are not modeled yet
  - `fail.reason_code` for reviewer taxonomy

Clinical example (future): `domains/rule_catalogs/healthcare/icd10_cm_v1/catalog.json`
with rules like code–description consistency — same engine, different catalog.

### Packet manifest

Pins:

- `required_document_types`
- optional `rulebook_id` (default for LC: `ucp_isbp_lc_v1`)
- `comparison_rules[]`: `{ rule_id, version, depends_on }` — **enabled subset** of the catalog

Changing enabled rules or rulebook version produces a new manifest digest.

### Discrepancy engine guarantees

1. **Fail closed**: missing or ungrounded operands → `ComparisonInputError` (no silent pass).
2. **Evidence preserving**: outcomes include `evidence[]` with `document_type_id`, `field_id`,
   `normalized_value`, `regions` per side.
3. **No decision authority**: dispositions are `PASS` or `REVIEW_CANDIDATE` only.
4. **Deterministic**: same extractions → same outcomes (replay-safe with `request_digest`).

### Agent / HITL role

Rules are deterministic. An **examination agent** (later harness milestone) may:

- Prioritize open findings,
- Apply name-variance judgment (ISBP-style “not identical but not conflicting”),
- Suggest standard citations for the examiner.

The agent never overrides a failed grounding check or auto-accepts a packet.

## Trade Finance: first catalog (`ucp_isbp_lc_v1`)

Aligned with ICC **UCP 600** (documentary examination, strict compliance as a
*human* standard) and **ISBP 821** (banking practice on invoices, transport docs).

**Executable today** (LC packet with five modeled types):

| rule_id | Intent |
| --- | --- |
| `ports_match_credit` | Loading/discharge consistent (B/L vs invoice) |
| `gross_weight_consistent` | B/L vs packing list |
| `beneficiary_name_variance` | COO vs invoice beneficiary |
| `insurance_coverage_matches_cif` | Coverage vs invoice total × basis % |

**Catalogued, not yet enabled** (need `documentary_credit` / SWIFT MT700 harness):

| rule_id | Intent |
| --- | --- |
| `invoice_amount_within_lc_tolerance` | UCP 14 / LC 39A tolerance |
| `beneficiary_matches_lc` | Names vs LC beneficiary field |
| `latest_shipment_date_respected` | B/L date vs LC 44C |

Enable these by extending `required_document_types` and adding rules to the manifest
when the LC type is modeled.

## Where to see it in the product

- **Packets** → run comparisons after assembly (`POST /v1/packets/{packet_id}/comparisons`).
- **API**: `GET /v1/playground/rule-catalogs` and `.../rule-catalogs/{rulebook_id}`.
- **Packet manifest** under `domains/trade_finance/letter_of_credit/v1/`.

## Adding a new sector rulebook

1. Add `domains/rule_catalogs/<sector>/<rulebook_id>/catalog.json`.
2. Register validation in `rules/registry.py` (identifier + digest pin).
3. Define a `packet_manifest.json` (or extend an existing packet) with `rulebook_id`
   and the chosen `comparison_rules`.
4. If needed, add a thin wrapper in `packets/comparisons.py` or call
   `evaluate_rulebook_rules` directly from the packet repository.

Do not embed sector logic in the engine — only new `check.op` primitives belong there.

### Example: healthcare (`claim_scrub_v1`)

`domains/rule_catalogs/healthcare/claim_scrub_v1/catalog.json` is an illustrative
second catalog (NCCI/LCD citations, all rules `executable: false` until claim-form
harnesses exist). Studio lists it under **Types → Rule catalogs**.

## Studio UI

- **Types → Rule catalogs** — browse rulebooks, standard pins, executable vs deferred rules.
- **Packets → packet detail** — shows linked rulebook for LC packets and **Run cross-document checks**.
- **Integrate** — links to catalog API and `POST /v1/packets/{id}/comparisons`.

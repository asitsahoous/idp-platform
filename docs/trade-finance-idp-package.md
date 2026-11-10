# Trade Finance IDP Package (`trade_finance_idp` v1)

Shippable vertical bundle for trade finance and invoice processing customers.

## Contents

| Layer | What ships |
| --- | --- |
| **Taxonomy** | 69 `trade_finance` document types (classify all workbook labels) |
| **Extract (modeled)** | `commercial_invoice`, `bill_of_lading`, `packing_list`, `certificate_of_origin`, `insurance_document`, **`documentary_credit`** (MT700 core) |
| **Packet: `letter_of_credit`** | Six required docs + **7 UCP/ISBP cross-checks** via `ucp_isbp_lc_v1` |
| **Packet: `invoice_processing`** | Commercial invoice only (extract path, no cross-rules yet) |
| **Check standards** | UCP 600 + ISBP 821 citations on each rule (not full ICC text) |

## API / Studio

- `GET /v1/playground/idp-packages`
- `GET /v1/playground/idp-packages/trade_finance/trade_finance_idp`
- Studio: **Types → TF IDP package**

## Executable UCP / ISBP checks (LC packet)

1. `beneficiary_matches_lc` — UCP 14(a)/(d)
2. `invoice_amount_within_lc_tolerance` — UCP 14(b), 30, field 39A
3. `lc_ports_match_transport` — credit 44E/44F vs B/L
4. `ports_match_credit` — B/L vs invoice
5. `gross_weight_consistent` — B/L vs packing list
6. `beneficiary_name_variance` — COO vs invoice (ISBP name practice)
7. `insurance_coverage_matches_cif` — UCP 28

Deferred: `latest_shipment_date_respected` (needs B/L shipment date field).

## Guarantees and priority-2 types

Guarantee family types are **classified** (`advance_payment_guarantee`, etc.) but have **no extract pack** yet — onboard via learning loop or next sprint harness work.

Manifest: `domains/trade_finance/trade_finance_idp/v1/package.json` (regenerate when taxonomy changes).

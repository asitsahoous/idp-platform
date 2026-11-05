# rules.md — Bill of Lading

Human-readable source of the rules, written for an examiner to read. This file is never executed. CI compiles it to the rule pack the platform runs (Blueprint, section 5.4). Scope for M1: only the two document-scoped rules run. The set-scoped rules run from M3, when packages and the letter of credit reference exist.

## Document-scoped

1. endorsement_presence. When issued_to_order is true, an endorsement must be present on the final page. Presence with legibility low or illegible raises its own exception, with the page region as evidence. Presence and legibility only; authenticity is out of scope for the platform.
2. goods_table_cross_check. gross_weight_kg is derived by summing the goods lines. The footer total is a cross-check only. A value sourced from the footer is a failed derivation, not a value. If the derived sum and the footer disagree, raise an exception.

## Set-scoped (from M3)

3. lc_name_conflict. Compare the beneficiary and shipper names across the invoice, bill of lading, and certificate of origin against the letter of credit. An exact-form mismatch is a discrepancy candidate recorded for the examiner, never an automatic rejection. A model assist may judge whether a form variance is a conflict candidate; the exception is raised by the rule, not by the model.
4. amount_consistency. The invoice total must sit within the tolerance the letter of credit states, read from the LC fields, never a hardcoded number. On a missing input, raise an exception.
5. port_match. The bill of lading ports must equal the letter of credit ports as UN/LOCODE codes. A transshipment port in the route is not a mismatch when the LC is silent or permits transshipment.

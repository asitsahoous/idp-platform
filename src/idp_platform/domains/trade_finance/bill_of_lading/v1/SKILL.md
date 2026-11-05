# SKILL.md — Bill of Lading

Source: Implementation Blueprint, section 5.2. This file ships in the type snapshot. The running graph reads it and never writes to it.

Purpose: extract the bill of lading fields declared in schema.json from the canonical parse artifact and return each value with its evidence region. Nothing else.

## Procedure, in order

1. Locate the carrier header and the title block. A document titled DRAFT or COPY is extracted in full and flagged non-original in the original_or_copy field.
2. Establish the three party blocks in order: shipper, consignee, notify party. Never promote the notify party into a blank consignee block. A blank consignee block returns null with null_reason not_present.
3. Extract the identifier block: B/L number, booking number, vessel, voyage, ports of loading and discharge.
4. Determine issued_to_order from the consignee block wording ("to order", "to the order of") before any endorsement work; the endorsement checks depend on it.
5. Extract the goods block through the Table element harness with the expected columns from schema.json. Weights come from the goods table. A footer total is a cross-check, never the source; when the table spans pages, the footer repeats the total and double counts if read as a row.
6. Read the endorsement region on the final page. Report presence and legibility. Never judge validity or authenticity.

## Abstain conditions

Return the field as an exception with the abstain error code rather than guessing when: the party block order cannot be established; the B/L number region is illegible; the document is a sea waybill (a different type; route the document to discovery).

## Output contract

Field names exactly as schema.json declares them. Every non-null value carries an evidence region. A value without evidence is an exception, not a guess. Money and weights are decimal strings, never floats. A null value always carries a null_reason.

## Per-field guidance

consignee_name: locate the consignee block; do not substitute the notify party, the freight forwarder, the issuing bank, or the carrier; if the block is blank, return null with not_present and let the rule pack raise the package exception; the evidence region must cover the consignee block itself, not a neighbouring block.

gross_weight_kg: derived from goods_lines by summing the line weights. The footer total is never the source; it is the cross-check the document rule compares against.

endorsement_legibility: report what the region supports (legible, low, illegible). Presence and legibility only; never judge validity or authenticity.

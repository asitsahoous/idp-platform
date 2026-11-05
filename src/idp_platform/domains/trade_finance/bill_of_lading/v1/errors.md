# errors.md — Bill of Lading

Adjudicated error entries, each with provenance and a promotion state (Blueprint, section 5.5). Candidate entries are never retrieved into a prompt as if they were instructions.

- ERR-2026-031 (promoted): on a Hapag house layout with a blank consignee block, the notify party was extracted as consignee. Correction, now in SKILL.md step 2 and in the consignee per-field guidance: a blank consignee block is null with not_present, never backfilled. Promoted into snapshot 1.4.0.
- ERR-2026-047 (candidate): a footer total weight was extracted instead of the table sum on a two-page goods table. Held as a candidate until a second occurrence or an eval case promotes it.

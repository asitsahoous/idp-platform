# Element Harness Registry

This module creates the governed read path for reusable document-element
capabilities. It is deliberately separate from the candidate and promotion
services: runtime may read a pinned skill and cell, but never write either.

## Three layers for every extraction field

1. The **platform element snapshot** supplies generic mechanics for one
   element kind: `Table`, `KeyValue`, `CheckboxMarks`, `FreeText`,
   `Presence`, `Handwriting`, `Text`, or `Derived`.
2. The **type-by-element cell** supplies narrow guidance for one element in
   one document type and version. It contains no raw customer document and
   may carry typed executor configuration, such as a table's column map or a
   derived field's declared input and scale.
3. The **type contract** owns field meaning, requiredness, normalization,
   consequence, and business validation.

The registry resolves all three and pins their SHA-256 digests into the
execution context. A later worker rejects an execution if a local snapshot
or cell no longer matches its pins.

## Skill and memory boundaries

Each platform element snapshot is a folder containing `SKILL.md`,
`errors.md`, `CHANGELOG.md`, and `element_manifest.json`. Its error file is
only a governed record of promoted generic mechanics. It must never receive
source text, images, annotations, or tenant-specific lessons.

Reviewer corrections and exception annotations live in the append-only
learning-evidence store with source and crop references, consent,
permission, reviewer, reason code, and provenance. The future M4 candidate
service will retrieve the element skill, type skill, and cell record, then
write a proposed immutable snapshot diff linked to those evidence IDs. It
cannot mutate a runtime snapshot. Evaluation and explicit approval remain
required to move a registry pin.

## Scope of this increment

This module adds the capability registry and initial cells for the existing
Bill of Lading and Certificate of Insurance fixtures. It does not claim that
all eight capabilities have executable production extractors yet. The next
element implementation increments will add safe parser/model adapters and
their dedicated evaluations one capability at a time.

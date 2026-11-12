# M4 candidate foundation

> Canonical M4 overview: [m4-adjudication-flywheel-candidates.md](m4-adjudication-flywheel-candidates.md). This file is the candidate-draft increment.

Candidate snapshots are immutable `DRAFT` records, not executable runtime
configuration. They can be created only from stored evidence that is a GOLD
correction or adjudication, explicitly grants `candidate_generation`, matches
the requested element kind, and has the required training consent.

Type-by-element cell candidates are additionally bound to the document type of
the evidence's originating package run. A request cannot redirect one document
type's correction to another type. Platform element candidates require
platform-element-training consent and cannot name a document type.

The candidate API has only create and tenant-scoped list operations. There is
no endpoint to edit a candidate, write an active skill/cell, alter prompts or
routes, train a model, or promote a candidate. Evaluation, human approval,
release, canary, and rollback remain M5 responsibilities.

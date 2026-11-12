# M4 labels and dataset snapshots

> Canonical M4 overview: [m4-adjudication-flywheel-candidates.md](m4-adjudication-flywheel-candidates.md). This file is the label/dataset increment.

`learning_labels` stores an immutable label only after an adjudicated field
correction. The repository accepts `GOLD` and `REVIEWED` corrections only;
accepts, abstentions, escalations, and excluded/conflicted adjudications cannot
be silently turned into training material. Each label persists the source run,
field occurrence, evidence regions, element type, and adjudication ID.

`dataset_snapshots` stores a tenant-scoped, append-only `DRAFT` membership set.
Its SHA-256 pin is computed over sorted label IDs, so membership—not submission
order—is reproducible. It has no endpoint or interface for serving a model,
editing a runtime rule, changing an element skill, or changing a type cell.

Promotion remains a later, separately approved M5 concern. Dataset creation is
admin-authorized and does not imply evaluation eligibility or deployment.

# M4 field review and adjudication

> Canonical M4 overview: [m4-adjudication-flywheel-candidates.md](m4-adjudication-flywheel-candidates.md). This file is the review-surface increment.

The review plane records three separate append-only facts:

1. A field occurrence ties a document field to its original value and one or
   more parser-grounded regions.
2. A signed reviewer records an `ACCEPT`, `CORRECT`, `ABSTAIN`, or `ESCALATE`
   decision. Only `CORRECT` can contain a corrected value.
3. A signed admin records a later quality adjudication (`GOLD`, `REVIEWED`,
   `WEAK`, `EXCLUDED`, or `CONFLICTED`).

Every write is tenant scoped, idempotency keyed, and append-only. The reviewer
and adjudicator identities are derived from verified OIDC `sub` claims; request
bodies cannot select them. The review surface is deliberately small and
server-rendered at `/review/packages/{run_id}`. It only displays stored,
evidence-addressed records; all writes remain authenticated API calls.

Neither a correction nor an adjudication modifies a live rule, prompt, model,
route, skill, or type×element cell. Those records are governed inputs to later
label/dataset and candidate/promotion stages.

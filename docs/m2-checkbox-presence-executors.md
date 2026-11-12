# Checkbox and Presence Executors

> Canonical M2 overview: [m2-element-harness-attribution.md](m2-element-harness-attribution.md). This file is the executor increment.

Checkbox/mark handling returns `checked`, `unchecked`, `ambiguous`, or
`obscured`, with the mark region and optional parser confidence. The executor
never turns ambiguity into a guessed answer.

Presence handling is separate. It determines only whether an expected marked,
signature, stamp, or text region is visibly present, absent, or ambiguous. A
present signature or stamp is not a claim of authenticity, authority, or legal
validity.

The Bill of Lading presence cell now declares the expected signature region,
allowed canonical element kind, and its illegibility token. The generic
presence executor supplies the evidence-backed presence result; the type
harness retains the trade-specific legibility and endorsement rule.

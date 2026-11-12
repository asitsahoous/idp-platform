# M2.6 Free Text and Handwriting executors

> Canonical M2 overview: [m2-element-harness-attribution.md](m2-element-harness-attribution.md). This file is the executor increment.

The `FreeText` executor returns only the ordered `text_block` regions declared
by a pinned type-by-element cell. It does not expand a search region, reorder
spans, summarize, or infer a business conclusion.

The `Handwriting` executor consumes only canonical `handwriting_region` lines.
Each line retains its parser candidate, confidence, page, and crop box. A line
below the cell-pinned threshold is represented as an explicit abstention; it is
never repaired, substituted, or promoted to a document decision.

The Certificate of Insurance fixture is the second runnable domain proof. Its
two-span coverage narrative and one handwritten underwriter note resolve from
the platform skills plus its own immutable cells. This is still fixture-only:
the saved parse JSON is the parser boundary, and no vision/OCR model or hosted
provider is enabled.

Any future correction is append-only evidence. It may become a candidate for a
new skill or cell version only through the M4/M5 governed learning path; it
cannot edit these active executors, snapshots, routes, or thresholds directly.

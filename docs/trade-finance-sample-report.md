# Trade Finance sample run report (no document content)

Input: the "IDP 2027 Strategy" archive supplied for Phase D, unpacked to a scratch directory outside the repo
(nothing from it is committed). Runner: `scripts/run_sample_pack.py` (local only, in-process API with the test
identity, no hosted model, no network). Per-file names are deliberately not recorded; hashes are 12-hex prefixes.

## Headline finding: the archive contains no trade-finance document samples
It is strategy, product, GTM and UI-design material. There is no letter of credit, bill of lading, invoice,
packing list, certificate or policy as a scan or PDF, so **no real-sample extraction result exists to report**.
Real-sample results below are about intake gating and fail-closed behaviour only. Real-document accuracy remains
unmeasured and needs actual presentation sets.

## Inventory (436 files)
| Kind | Count | Notes |
|---|---|---|
| PNG | 223 | PRD/playground screen mock-ups (UI screens, not documents) |
| Markdown | 72 | |
| CSV | 63 | acceptance maps |
| SVG | 30 | figures |
| DOCX | 28 | strategy/spec documents, incl. one Trade Finance Packet concept note |
| HTML | 7 | |
| JSON | 4 | one Bill of Lading "build contract" set (schema, routing policy, expected extraction, parse artifact) |
| MP4 | 3 | |
| XLSX / PPTX / ZIP / no extension | 2 / 2 / 1 / 1 | |

## Lane mapping
The platform has five Trade Finance extraction lanes: `bill_of_lading`, `commercial_invoice`, `packing_list`,
`insurance_document`, `certificate_of_origin`. The concept note names six core presentation documents: those five
plus the credit itself.

| Source material | Lane |
|---|---|
| Bill of Lading build-contract parse artifact (1 file) | `bill_of_lading` |
| Bill of Lading schema / routing policy / expected extraction (3 files) | `bill_of_lading` (contract material, not a source document) |
| Trade Finance concept note | defines the six core types; no lane input |
| 223 PNGs | none: UI screens |
| everything else | none: not a document source |

The credit has no extraction lane. It is now a registered classifier type (`documentary_credit`, marker rules only):
it can be recognised and routed, but `extraction_supported` is false, it cannot be submitted as a package type
(404), and nothing can be extracted or accepted from it. Other types the concept note lists (air waybill, bill of
exchange, inspection/beneficiary/weight certificates, shipping guarantee, sector documents) are deliberately not
registered: the note puts them after the six core documents.

## Pipeline results
| Group | Files | Result |
|---|---|---|
| Non-document files (docx, csv, md, svg, html, xlsx, pptx, zip, json contracts, no-extension) | 209 | Refused at intake, HTTP 415 |
| Videos over the upload limit | 3 | Refused at intake, HTTP 413 |
| Bill of Lading parse artifact | 1 | Valid canonical parse; local classifier: `bill_of_lading`, KNOWN (5 markers). Submitted as `bill_of_lading`: run FAILED with `UnsupportedInput`, never accepted |
| PNG screens, bounded parse attempts | 2 | Submitted under an operator-declared type (`commercial_invoice`): runs FAILED `UnsupportedInput`, never accepted |
| PNG screens, not attempted | 221 | Not parsed (bounded run); unclassified, never auto-accepted |

AUTO_ACCEPTED count across all samples: **0**.

### Why the Bill of Lading parse artifact fails
The pipeline only trusts a saved parse artifact whose digest equals the pinned fixture for that type. This archive's
Bill of Lading files differ byte-for-byte from the repo's pinned fixtures (all three compared files have different
digests), so the worker treats it as an ordinary source and routes it to the Docling sandbox, which rejects a JSON
source. That is the intended fail-closed outcome. The archive's contract was not substituted for the repo's
fixtures (golden fixtures are never edited). Whether the two versions are meant to converge is an open question.

### Docling in this environment
Both bounded image parse attempts ended with the sandbox's generic "failed safely". A direct run of the worker
hung for more than two minutes with no output, consistent with it trying to fetch model weights. I stopped it and
made no attempt to allow network access. Image/PDF parsing is therefore **unverified on this machine**; the cause
was not diagnosed.

## Learning loop
Exercised separately and only on synthetic in-repo fixtures:
`tests/acceptance/test_m5_learning_loop.py` (reviewer correction, pattern memory, draft candidate, held-out gate,
separate-admin approval, shadow, canary, with no-automatic-promotion and no-mutation-surface assertions).
No real-sample data entered the loop.

## Side effect worth knowing
Running the archive exposed that intake accepted arbitrary files labelled as octet-stream (209 of them queued).
Intake now refuses unsupported or mislabelled sources with 415 before queueing anything.

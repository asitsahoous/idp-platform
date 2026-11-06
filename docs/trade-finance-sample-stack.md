# Trade Finance sample stack

How we handle Trade Finance test documents across machines (Windows + macOS), and what does
and does not belong in GitHub.

## Two tiers of samples

| Tier | Where it lives | Purpose |
|---|---|---|
| Committed samples | `samples/trade_finance/` (in git) | Small, text-only canonical parse-artifact JSON; fast regression and CI; reproducible |
| Bulk document stack | Google Drive (outside git) | The ~2500 real/scanned Trade Finance documents for volume/throughput testing |

The bulk stack is **never** committed: it is large and binary (the current zip is ~666 MB,
well past GitHub's 100 MB file limit) and may contain sensitive content. Only scripts,
manifests, and content-free reports go in git — `scripts/run_sample_pack.py` deliberately
reports hashes and outcomes, never file names or content.

## Classification coverage of the stack

The real stack spans ~60 document types; only 6 are modeled for extraction today. Every
type in the stack is nonetheless classified correctly because the classifier's markers are
built from the canonical taxonomy registry. Types without a pack route to onboarding rather
than extraction, and genuinely new types produce a reviewable onboarding proposal. See
[`document-type-taxonomy.md`](document-type-taxonomy.md).

## The committed generator

`scripts/generate_trade_finance_samples.py` deterministically emits canonical parse-artifact
JSON across the registered Trade Finance doctypes (`commercial_invoice`, `insurance_document`,
`certificate_of_origin`, `bill_of_lading`, `packing_list`). A given `--seed` yields
byte-identical output on Windows and macOS, so both machines test on identical inputs.

- Small committed set: `--count 24 --seed 1 --out samples/trade_finance`.
- Large scale run: `--count 2500 --seed 7 --out .data/trade_finance_samples` (gitignored).

## Getting the real stack onto a machine

The authoritative copy is in Google Drive under the Iron Mountain account
(`asitkumar.sahoo@ironmountain.com`). Note: Iron Mountain policy blocks sharing Drive files
out to personal Google accounts, so download it while signed into the Iron Mountain account.

1. Download the Trade Finance zip from Drive (file: `Coforge TF Sample Creation-*.zip`).
2. Extract into a gitignored folder, e.g. `.data/trade_finance_samples/`.
3. Run it through the pipeline:
   ```
   uv run python scripts/run_sample_pack.py \
       --samples .data/trade_finance_samples \
       --database-url postgresql://idp@localhost:5432/idp_acceptance_local?sslmode=disable \
       --report .data/tf_sample_report.json \
       --private-map .data/tf_private_map.json
   ```

## The real corpus (Coforge TF Sample Creation)

Inventory of the stack this sample set is modeled on (~701 MB, 791 files):

- **762 PDFs** plus a few `.xlsx`/`.docx`/`.jpg` and one planning `.pptx`.
- **The PDFs are scanned images** (no text layer) — a real run needs OCR via Docling, not
  plain text extraction. Each page renders cleanly with `pypdfium2`.
- Three top-level groups:
  - `Doc Packs/` — multi-document LC packets organized by **commodity** (Clothes, Cocoa
    Butter, Raw Cotton, Tea, Seafood, Metal, Medical Supplies, ...), each with **Good** and
    **Bad** sets and matching individual good/bad docs. Ideal for packet classification,
    splitting, and accept/reject testing.
  - `Individual Docs/` — single documents under `Compliance Mandatory Fields`,
    `Guarantees Documents`, `Priority 1`, `Priority 2`, grouped into Sets.
  - `Multi Language Samples/` — Arabic, Chinese, French, German, Spanish, Thai, Bahasa
    Indonesia doc packs for multilingual testing.
- Documents are **commodity-themed and cross-referenced** (an invoice cites the B/L number,
  the B/L cites the packing list number, all sharing one commodity and parties). The
  committed generator reproduces this coherence via a per-document "deal" context.

### Doctypes present vs. modeled

The platform currently has executable extraction bindings for five TF doctypes
(`commercial_invoice`, `bill_of_lading`, `packing_list`, `certificate_of_origin`,
`insurance_document`) plus `certificate_of_insurance` (insurance sector), and recognizes
`documentary_credit` for routing/review only.

The corpus contains **many more** doctypes that are not yet modeled, including: certificate
of analysis, inspection certificate, air waybill / master air waybill / house air waybill,
certificate of weight & quality, phytosanitary / veterinary / fumigation / CITES
certificates, bank / performance / advance-payment / retention / shipping guarantees, SWIFT
MT700/701/707/708 messages, charter party, delivery orders, credit/debit notes, proforma
invoices, CMR/CIM waybills, and more.

**Recommendation:** add classifier markers (routing/review-only, like `documentary_credit`)
for the high-frequency new doctypes first — certificate of analysis, inspection certificate,
air waybill — then element contracts/extraction packs as prioritized. The committed sample
generator can be extended per new doctype once markers exist.

## If the stack is PDFs/images (not canonical JSON)

Raw PDFs/images require Docling parsing, and `run_sample_pack.py` bounds that with
`--max-parses` (default 2) so it will not run thousands of heavy parses. For a repeatable
2500-doc run, pre-convert the PDFs to canonical parse-artifact JSON once and store the JSON
in `.data/`, then run the pack over the JSON (fast, deterministic). A pre-conversion helper
can be added when the stack format is confirmed.

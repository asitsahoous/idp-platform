# Trade Finance sample documents (git-safe)

These are small, text-only **canonical parse-artifact JSON** documents that the pipeline
accepts directly (media type `application/vnd.idp.parse+json`) — no PDF/Docling step needed.
They are the version-controlled stand-ins for the bulk document stack that lives **outside**
the repo (the Coforge TF zip in Google Drive, ~666 MB), which must not be committed.

## What is here

- `tf_<doctype>_<n>.json` — 40 canonical parse artifacts across the registered Trade Finance
  doctypes: `commercial_invoice`, `insurance_document`, `certificate_of_origin`,
  `bill_of_lading`, `packing_list`.
- `manifest.json` — the seed, count, and each sample's `document_type_id`, `source_sha256`,
  and any deliberate `flaw` (e.g. a dropped field or ambiguous mark that drives a review path).
- `tf_mixed_invoice_packing.json` — two-page LC-style mix (invoice + packing list) for
  worker segment fan-out proving; checked by `scripts/verify_trade_finance_corpus.py`.

Samples are **commodity-themed and cross-referenced** (invoice ↔ B/L ↔ packing list share one
commodity, parties, and reference numbers), mirroring the real Coforge TF corpus — with
realistic context fields (terms of payment, Incoterms, HS codes, SWIFT) that the extraction
contracts ignore but that make the documents read realistically.

Every committed sample is schema-valid (`parser_gateway._validate_document`) and classifies
to its intended type (`runtime.packet_stages.classify`) — verified at 40/40.

## Regenerate / scale up

The set is produced deterministically — a given `--seed` yields byte-identical files on
Windows and macOS.

```
# Regenerate this committed set:
uv run python scripts/generate_trade_finance_samples.py --count 40 --seed 1 \
    --out samples/trade_finance --manifest samples/trade_finance/manifest.json

# Generate a large volume for a scale run into a gitignored folder (NOT committed):
uv run python scripts/generate_trade_finance_samples.py --count 2500 --seed 7 \
    --out .data/trade_finance_samples
```

## Run them through the pipeline

Use the sample-pack runner against an isolated acceptance database (see
`docs/local-setup-mac.md` or `docs/archive/test-environment-setup-checkpoint.md` for Postgres setup):

```
uv run python scripts/run_sample_pack.py \
    --samples samples/trade_finance \
    --database-url postgresql://idp@localhost:5432/idp_acceptance_local?sslmode=disable \
    --report .data/tf_sample_report.json
```

## The real document stack

The ~2500 real/scanned Trade Finance documents stay in Google Drive, not in git. On any
machine, download and extract them into a gitignored folder (e.g. `.data/trade_finance_samples/`)
and point `run_sample_pack.py` at it. See `docs/trade-finance-sample-stack.md`.

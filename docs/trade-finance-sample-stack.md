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

## If the stack is PDFs/images (not canonical JSON)

Raw PDFs/images require Docling parsing, and `run_sample_pack.py` bounds that with
`--max-parses` (default 2) so it will not run thousands of heavy parses. For a repeatable
2500-doc run, pre-convert the PDFs to canonical parse-artifact JSON once and store the JSON
in `.data/`, then run the pack over the JSON (fast, deterministic). A pre-conversion helper
can be added when the stack format is confirmed.

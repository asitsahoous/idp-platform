# Playground upload samples (Iron Mountain IDP Studio)

Small PDF and Excel files for **processor tests** in the Playground lab: Parse, Classify, Split, Extract. Excel files are checked into the repo for later parser work; they are not Studio v1 cards.

Regenerate the binaries (content is fixed; output is deterministic):

```bash
uv run python scripts/generate_playground_upload_samples.py
```

## Which file to use

| File | Processor | What to verify |
|------|-----------|----------------|
| `01_parse_simple_invoice.pdf` | Parse | Columns, table, reading order, layout boxes |
| `02_parse_multipage_report.pdf` | Parse | Multi-page headers, TOC, nested tables |
| `03_parse_scanned_style.pdf` | Parse | Rasterized page through the sandbox parser |
| `04_extract_fields_and_table.pdf` | Extract | Key-value fields + table + evidence |
| `05_extract_citations.pdf` | Extract | Citations and reference block |
| `06_split_lc_packet.pdf` | Split | Sub-documents with original page bounds |
| `07_parse_excel_single_sheet.xlsx` | (not in v1 cards) | Single-sheet tabular export |
| `08_parse_excel_multi_sheet.xlsx` | (not in v1 cards) | Multiple sheets |

Ground-truth hints: `expected_extraction.json`. Index: `manifest.json`. Contract: `docs/iron-mountain-idp-samples-map.md`.

## Related corpora

- Trade Finance JSON parse artifacts: `samples/trade_finance/`
- Large scanned TF stack: see `samples/trade_finance/README.md`

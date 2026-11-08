# Playground upload samples (Unsililoed AI)

Small PDF and Excel files mapped to the **Get started** cards on the Unsililoed demo dashboard: **Parse Documents**, **Extract Data**, **Split Documents**, and **Parse Excel**.

Regenerate the binaries (content is fixed; output is deterministic):

```bash
uv run python scripts/generate_playground_upload_samples.py
```

## Which file to use

| File | Dashboard feature | What to verify |
|------|-------------------|----------------|
| `01_parse_simple_invoice.pdf` | Parse Documents | Columns, table, reading order → Markdown/JSON |
| `02_parse_multipage_report.pdf` | Parse Documents | Multi-page headers, TOC, nested tables |
| `03_parse_scanned_style.pdf` | Parse Documents | OCR on a rasterized bill-of-lading page |
| `04_extract_fields_and_table.pdf` | Extract Data | Key-value fields + coverage table + confidence |
| `05_extract_citations.pdf` | Extract Data | In-text `[1]`/`[2]` citations and reference block |
| `06_split_lc_packet.pdf` | Split Documents | 3 sub-documents × 2 pages (invoice, COO, packing list) |
| `07_parse_excel_single_sheet.xlsx` | Parse Excel | Single-sheet tabular export |
| `08_parse_excel_multi_sheet.xlsx` | Parse Excel | Multiple sheets (merged header on Summary) |

Ground-truth hints for extract/split checks live in `expected_extraction.json`. A machine-readable index is in `manifest.json`.

## Related in-repo corpora

- **Trade Finance JSON parse artifacts** (no PDF step): `samples/trade_finance/` — for the local IDP pipeline and evaluation harness.
- **Large scanned TF stack**: external Drive bundle; see `samples/trade_finance/README.md`.

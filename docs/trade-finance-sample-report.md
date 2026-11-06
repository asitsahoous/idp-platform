# Trade Finance sample pack run (Drive zip, content-free)

**Source:** local zip on the machine (not in this repository).  
**Run:** `scripts/run_sample_pack.py` with `--max-parses 2` (bounded Docling attempts on images/PDFs).  
**Artifacts:** aggregate metrics only — see `trade-finance-sample-report.json` (hashes are truncated to 12 hex chars; no file names or content).

## Summary (436 files in archive)

| Count | Meaning |
| --- | --- |
| 212 | Rejected at intake (`415` Unsupported Media Type) — not accepted document sources (e.g. `.docx`, `.md`, `.csv`, video, etc.). |
| 221 | PNG/TIFF/PDF paths: parse **not attempted** after the bounded parse budget (`--max-parses 2`); **never auto-accepted**. |
| 3 | Submitted to worker (2 PNG + 1 bounded PDF attempt): Docling raised **unsupported input** (`Docling parser failed safely`); **auto_accepted: 0**. |
| 1 | Valid canonical parse JSON (fixture-shaped): classified in pipeline; not used as accuracy evidence for real documents. |

**Conclusion:** this archive is strategy/UI material (screens, docs, spreadsheets), not a pack of trade-finance **document** samples. There is **no** reliable end-to-end accuracy or calibration metric from these files until you provide PDFs/images/parse artifacts aligned to the five TF lanes (or expand intake for Office formats under explicit governance).

## Reproducibility

Recreate the JSON locally (do not commit private maps with paths if you publish the repo):

```bash
uv run python scripts/run_sample_pack.py --samples <unpacked_zip_root> --database-url postgresql://.../idp_sample_* --report docs/trade-finance-sample-report.json
```

Use a disposable `idp_sample_*` database; apply migrations via the script.

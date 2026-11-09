# Samples map — quick-run contract

`GET /v1/playground/contract` → `quick_samples`. Each item: `id`, `label`, `processor`, `mode` (`intake` \| `fixture`), plus path or sector/type/version.

| id | processor | mode | path or pack |
|---|---|---|---|
| parse_simple_invoice | parse | intake | samples/playground_uploads/01_parse_simple_invoice.pdf |
| parse_multipage_report | parse | intake | samples/playground_uploads/02_parse_multipage_report.pdf |
| parse_scanned_style | parse | intake | samples/playground_uploads/03_parse_scanned_style.pdf |
| extract_fields_table | extract | intake | samples/playground_uploads/04_extract_fields_and_table.pdf |
| extract_citations | extract | intake | samples/playground_uploads/05_extract_citations.pdf |
| split_lc_packet | split | intake | samples/playground_uploads/06_split_lc_packet.pdf |
| mixed_lc | split | intake | samples/trade_finance/tf_mixed_invoice_packing.json |
| commercial_invoice | extract | fixture | trade_finance/commercial_invoice/v1 |
| insurance_coi | extract | fixture | insurance/certificate_of_insurance/v1 |

Excel `07`/`08` are **not** Studio cards until an Excel parser exists.

`playground_uploads/README.md` must describe Iron Mountain processor tests only.

#!/usr/bin/env python3
"""Generate PDF and Excel files for Unsililoed / IDP playground upload testing.

Each output file targets one dashboard capability: parse, extract, split, or parse Excel.
Re-run with --out to regenerate byte-identical artifacts (fixed content, no randomness).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pypdf import PdfReader, PdfWriter


OUT_DEFAULT = Path("samples/playground_uploads")


class PlaygroundPdf(FPDF):
    def header(self) -> None:
        if getattr(self, "_show_header", True):
            self.set_font("Helvetica", "I", 8)
            self.cell(0, 8, getattr(self, "_header_text", ""), align="R", new_x="LMARGIN", new_y="NEXT")

    def footer(self) -> None:
        if getattr(self, "_show_footer", True):
            self.set_y(-12)
            self.set_font("Helvetica", "I", 8)
            self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")


def _write_invoice_layout(pdf: PlaygroundPdf) -> None:
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "COMMERCIAL INVOICE", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 10)
    left = [
        "Invoice No: INV-2026-9042",
        "Date: 15 January 2026",
        "Seller: MEDGLOVE MANUFACTURING SDN BHD",
        "Buyer: BLUEWATER EXPORTS PVT LTD",
    ]
    right = [
        "Currency: USD",
        "Incoterms: CIF SINGAPORE",
        "Port of Loading: VANCOUVER (CAVAN)",
        "Port of Discharge: SINGAPORE (SGSIN)",
    ]
    y0 = pdf.get_y()
    pdf.set_x(15)
    for line in left:
        pdf.cell(95, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(y0)
    pdf.set_x(110)
    for line in right:
        pdf.cell(95, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Line items", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 9)
    col_w = (25, 70, 25, 25, 30)
    headers = ("Item", "Description", "Qty", "Unit", "Amount USD")
    for w, h in zip(col_w, headers, strict=True):
        pdf.cell(w, 7, h, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    rows = [
        ("1", "Surgical gloves latex PF, cartons", "120", "CTN", "18,600.00"),
        ("2", "Nitrile exam gloves, cartons", "80", "CTN", "9,920.00"),
        ("3", "Ocean freight surcharge", "1", "LS", "1,250.00"),
    ]
    for row in rows:
        for w, cell in zip(col_w, row, strict=True):
            pdf.cell(w, 7, cell, border=1)
        pdf.ln()
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 8, "Total: USD 29,770.00", align="R", new_x="LMARGIN", new_y="NEXT")


def build_parse_simple_invoice(path: Path) -> None:
    pdf = PlaygroundPdf()
    pdf.alias_nb_pages()
    pdf._header_text = "Sample doc 01 - Parse (layout + table)"
    pdf.add_page()
    _write_invoice_layout(pdf)
    pdf.output(str(path))


def build_parse_multipage_report(path: Path) -> None:
    pdf = PlaygroundPdf()
    pdf.alias_nb_pages()
    pdf._header_text = "Unsililoed playground - quarterly operations brief"
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "Operations Brief Q4 2025", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(pdf.epw, 6, "Executive summary: volume through Singapore hub rose 12% YoY with stable on-time delivery.")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Table of contents", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for item in ("1. Shipment mix", "2. Risk register", "3. Appendix - lane KPIs"):
        pdf.cell(0, 6, item, new_x="LMARGIN", new_y="NEXT")

    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "1. Shipment mix", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        pdf.epw,
        5,
        "Breakbulk and containerized medical consumables accounted for 64% of TEUs. "
        "Primary lanes: Vancouver to Singapore, Rotterdam to Houston.",
    )
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9)
    for h, w in zip(("Lane", "TEU", "OTD %"), (60, 30, 30), strict=True):
        pdf.cell(w, 7, h, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for row in (("CAVAN-SGSIN", "412", "97.2"), ("NLRTM-HOU", "188", "94.1")):
        for cell, w in zip(row, (60, 30, 30), strict=True):
            pdf.cell(w, 7, cell, border=1)
        pdf.ln()

    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "2. Risk register (excerpt)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(pdf.epw, 5, "R-14: Certificate-of-origin signature variance - mitigated via secondary stamp check.")
    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(pdf.epw, 5, "Sidebar: See trade-finance sample pack for LC-aligned synthetic corpora.")
    pdf.output(str(path))


def build_parse_scanned_style(path: Path, tmp_dir: Path) -> None:
    """Rasterize a slightly degraded page image into a one-page PDF (scan-like)."""
    img_path = tmp_dir / "_scan_page.png"
    w, h = 850, 1100
    img = Image.new("RGB", (w, h), color=(245, 242, 235))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
        font_sm = font
    draw.text((60, 80), "BILL OF LADING - COPY", fill=(30, 30, 30), font=font)
    lines = [
        "B/L No: SGLU2849102",
        "Shipper: MEDGLOVE MANUFACTURING SDN BHD",
        "Consignee: BLUEWATER EXPORTS PVT LTD",
        "Vessel: MV Pacific Accord",
        "Port of Loading: Vancouver, Canada",
        "Port of Discharge: Singapore",
        "Gross weight: 18,420 KGS",
    ]
    y = 150
    for line in lines:
        draw.text((60, y), line, fill=(40, 40, 40), font=font_sm)
        y += 42
    img = img.filter(ImageFilter.GaussianBlur(radius=0.4))
    img.save(img_path)

    pdf = PlaygroundPdf(orientation="P", unit="pt", format=(w * 0.75, h * 0.75))
    pdf._show_header = pdf._show_footer = False
    pdf.add_page()
    pdf.image(str(img_path), x=0, y=0, w=pdf.w)
    pdf.output(str(path))


def build_extract_fields_and_table(path: Path) -> None:
    pdf = PlaygroundPdf()
    pdf._header_text = "Sample 04 - Extract fields & table"
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Marine Cargo Insurance Application", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 10)
    fields = [
        ("Policy holder:", "Bluewater Exports Pvt Ltd"),
        ("Policy number:", "MCI-2026-77821"),
        ("Effective date:", "2026-02-01"),
        ("Expiry date:", "2027-01-31"),
        ("Insured value (USD):", "125000"),
        ("Voyage:", "Vancouver to Singapore"),
    ]
    for label, value in fields:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(45, 7, label)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 7, value, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Coverage schedule", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 9)
    for w, h in zip((50, 80, 35, 35), ("Code", "Peril", "Limit", "Deductible"), strict=True):
        pdf.cell(w, 7, h, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for row in (
        ("A", "All risks - cargo", "125000", "2500"),
        ("B", "General average", "125000", "0"),
        ("W", "War & strikes", "125000", "5000"),
    ):
        for w, cell in zip((50, 80, 35, 35), row, strict=True):
            pdf.cell(w, 7, cell, border=1)
        pdf.ln()
    pdf.output(str(path))


def build_extract_citations(path: Path) -> None:
    pdf = PlaygroundPdf()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Layout-aware parsing in trade finance", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        pdf.epw,
        5,
        "Recent work shows that preserving reading order improves field recall on LC packets [1]. "
        "Table detection remains brittle on merged cells unless row headers are inferred [2, p. 14].",
    )
    pdf.ln(3)
    pdf.multi_cell(pdf.epw, 5, "Our evaluation aligns with Smith et al. (2024) on confidence-calibrated extraction [3].")
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "References", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    refs = [
        "[1] J. Chen and R. Okonkwo, Document AI for trade finance, 2023.",
        "[2] M. Patel, Structured extraction under layout shift, Proc. IDP, 2024.",
        "[3] A. Smith et al., Calibrated confidence for production IDP, arXiv:2408.01922, 2024.",
    ]
    pdf.set_x(pdf.l_margin)
    for ref in refs:
        pdf.multi_cell(pdf.epw, 5, ref)
    pdf.output(str(path))


def _standalone_doc(title: str, body_lines: list[str]) -> bytes:
    pdf = PlaygroundPdf()
    pdf._show_header = pdf._show_footer = False
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 12, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for line in body_lines:
        pdf.cell(0, 7, line, new_x="LMARGIN", new_y="NEXT")
    tmp = Path("_tmp_split.pdf")
    pdf.output(str(tmp))
    data = tmp.read_bytes()
    tmp.unlink(missing_ok=True)
    return data


def build_split_packet(path: Path) -> None:
    writer = PdfWriter()
    parts = [
        (
            "DOCUMENT 1 OF 3 - COMMERCIAL INVOICE",
            [
                "Invoice No: INV-2026-4410",
                "Seller: Medglove Manufacturing",
                "Buyer: Bluewater Exports",
            ],
        ),
        (
            "DOCUMENT 2 OF 3 - CERTIFICATE OF ORIGIN",
            [
                "COO Ref: CO-2026-SG-0091",
                "Country of origin: Malaysia",
                "HS Code: 401519",
            ],
        ),
        (
            "DOCUMENT 3 OF 3 - PACKING LIST",
            [
                "Shipment ref: SHP-88421",
                "Total cartons: 200",
                "Gross weight: 18420 KGS",
            ],
        ),
    ]
    for title, lines in parts:
        for page in range(2):
            suffix = f" (continued p.{page + 2})" if page else ""
            blob = _standalone_doc(title + suffix, lines if page == 0 else lines + ["- see line items on prior page -"])
            reader = PdfReader(__import__("io").BytesIO(blob))
            writer.add_page(reader.pages[0])
    with path.open("wb") as fh:
        writer.write(fh)


def build_excel_single(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Shipments"
    headers = ("Reference", "Origin", "Destination", "TEU", "Status")
    ws.append(headers)
    for row in (
        ("SHP-1001", "Vancouver", "Singapore", 42, "In transit"),
        ("SHP-1002", "Rotterdam", "Houston", 18, "Delivered"),
        ("SHP-1003", "Shanghai", "Los Angeles", 55, "Booked"),
    ):
        ws.append(row)
    for col in range(1, 6):
        ws.column_dimensions[get_column_letter(col)].width = 16
    wb.save(path)


def build_excel_multi(path: Path) -> None:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    summary["A1"] = "LC Packet KPIs"
    summary["A1"].font = Font(bold=True, size=14)
    summary.merge_cells("A1:D1")
    summary.append(())
    summary.append(("Metric", "Q3", "Q4", "Delta"))
    for row in (
        ("Documents parsed", 1240, 1388, "+11.9%"),
        ("Fields auto-approved", 0.82, 0.86, "+4 pts"),
        ("Review queue hours", 312, 271, "-13.1%"),
    ):
        summary.append(row)
    summary["A2"].fill = PatternFill("solid", fgColor="E8EEF7")

    detail = wb.create_sheet("LineItems")
    detail.append(("SKU", "Description", "Qty", "UOM", "Value USD"))
    detail.append(("GLV-L-100", "Latex gloves PF", 120, "CTN", 18600))
    detail.append(("GLV-N-200", "Nitrile gloves", 80, "CTN", 9920))
    detail["B2"].alignment = Alignment(wrap_text=True)

    meta = wb.create_sheet("Metadata")
    meta["A1"] = "generator"
    meta["B1"] = "generate_playground_upload_samples.py"
    meta["A2"] = "purpose"
    meta["B2"] = "Parse Excel - multi-sheet"
    wb.save(path)


def write_manifest(out: Path) -> None:
    manifest = {
        "purpose": "Upload these files in the Unsililoed AI playground (Parse, Extract, Split, Parse Excel).",
        "files": [
            {"name": "01_parse_simple_invoice.pdf", "feature": "Parse Documents", "notes": "Two-column header + line-item table"},
            {"name": "02_parse_multipage_report.pdf", "feature": "Parse Documents", "notes": "3 pages, header/footer, TOC, tables"},
            {"name": "03_parse_scanned_style.pdf", "feature": "Parse Documents", "notes": "Rasterized B/L page (OCR-friendly)"},
            {"name": "04_extract_fields_and_table.pdf", "feature": "Extract Data", "notes": "Labeled fields + coverage table"},
            {"name": "05_extract_citations.pdf", "feature": "Extract Data", "notes": "In-text citations and reference list"},
            {"name": "06_split_lc_packet.pdf", "feature": "Split Documents", "notes": "6 pages, 3 logical sub-documents (2 pages each)"},
            {"name": "07_parse_excel_single_sheet.xlsx", "feature": "Parse Excel", "notes": "One sheet, tabular data"},
            {"name": "08_parse_excel_multi_sheet.xlsx", "feature": "Parse Excel", "notes": "Summary + line items + metadata"},
        ],
        "expected_extraction": "expected_extraction.json",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def write_expected_extraction(out: Path) -> None:
    expected = {
        "04_extract_fields_and_table.pdf": {
            "policy_holder": "Bluewater Exports Pvt Ltd",
            "policy_number": "MCI-2026-77821",
            "effective_date": "2026-02-01",
            "insured_value_usd": "125000",
            "table_rows": 3,
        },
        "05_extract_citations.pdf": {
            "in_text_citation_ids": ["1", "2", "3"],
            "reference_count": 3,
        },
        "06_split_lc_packet.pdf": {
            "expected_segments": [
                {"title_contains": "COMMERCIAL INVOICE", "pages": 2},
                {"title_contains": "CERTIFICATE OF ORIGIN", "pages": 2},
                {"title_contains": "PACKING LIST", "pages": 2},
            ]
        },
    }
    (out / "expected_extraction.json").write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_DEFAULT)
    args = parser.parse_args()
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / ".tmp"
    tmp.mkdir(exist_ok=True)

    build_parse_simple_invoice(out / "01_parse_simple_invoice.pdf")
    build_parse_multipage_report(out / "02_parse_multipage_report.pdf")
    build_parse_scanned_style(out / "03_parse_scanned_style.pdf", tmp)
    build_extract_fields_and_table(out / "04_extract_fields_and_table.pdf")
    build_extract_citations(out / "05_extract_citations.pdf")
    build_split_packet(out / "06_split_lc_packet.pdf")
    build_excel_single(out / "07_parse_excel_single_sheet.xlsx")
    build_excel_multi(out / "08_parse_excel_multi_sheet.xlsx")
    write_manifest(out)
    write_expected_extraction(out)

    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    print(f"Wrote playground upload samples to {out.resolve()}")


if __name__ == "__main__":
    main()

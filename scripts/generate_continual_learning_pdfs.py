#!/usr/bin/env python3
"""Generate real PDF corpus for end-to-end Docling + Qwen continual learning evaluation.

Produces deterministic, byte-reproducible PDFs across 6 layout families (12 train + 18 heldout),
including a cohesive 5-document Letter of Credit packet, a 3-page combined packet PDF for
split/fanout verification, and an unmodeled Bonded Warehouse Receipt PDF for onboarding verification.
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
from typing import Any

from fpdf import FPDF
from pypdf import PdfReader, PdfWriter

OUT_DEFAULT = Path("samples/continual_learning/pdfs")
MANIFEST_DEFAULT = Path("samples/continual_learning/pdf_corpus_manifest.json")


class LearningPdf(FPDF):
    def header(self) -> None:
        if getattr(self, "_header_note", ""):
            self.set_font("Helvetica", "I", 8)
            self.cell(0, 7, getattr(self, "_header_note", ""), align="R", new_x="LMARGIN", new_y="NEXT")


def _new_pdf(note: str = "") -> LearningPdf:
    pdf = LearningPdf()
    pdf._header_note = note
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    return pdf


def _render_kv_lines(pdf: FPDF, title: str, subtitle: str, lines: list[str]) -> None:
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    if subtitle:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, subtitle, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "", 10)
    for line in lines:
        pdf.cell(0, 7, line, new_x="LMARGIN", new_y="NEXT")


def _render_table(
    pdf: FPDF,
    caption: str,
    headers: tuple[str, ...],
    widths: tuple[int, ...],
    rows: list[tuple[str, ...]],
) -> None:
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, caption, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 9)
    for header, width in zip(headers, widths, strict=True):
        pdf.cell(width, 7, header, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for row in rows:
        for cell, width in zip(row, widths, strict=True):
            pdf.cell(width, 7, cell, border=1)
        pdf.ln()


def _pdf_bytes(pdf: FPDF) -> bytes:
    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def _build_sales_advice_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Trade Settlement Form - SA")
    _render_kv_lines(
        pdf,
        "SALES ADVICE",
        "Settlement Schedule & Export Billing",
        [
            f"Inv Ref: {f['invoice_number']}",
            f"Vendor: {f['beneficiary_name']}",
            f"Currency: {f['currency']}",
            f"Grand Sum: {f['invoice_total']}",
            f"Load Harbour: {f['port_of_loading_label']} ({f['port_of_loading']})",
            f"Discharge Harbour: {f['port_of_discharge_label']} ({f['port_of_discharge']})",
        ],
    )
    return _pdf_bytes(pdf)


def _build_bordereau_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Marine Risk Underwriting Schedule")
    _render_kv_lines(
        pdf,
        "CARGO UNDERWRITING BORDEREAU",
        "Marine Open Cover Declaration",
        [
            f"Bordereau Ref: {f['insurance_document_number']}",
            f"Underwriter: {f['insurer_name']}",
            f"Assured Party: {f['insured_name']}",
            f"Currency: {f['currency']}",
            f"Covered Valuation: {f['coverage_amount']}",
            f"Basis Pct: {f['coverage_basis_percent']}",
        ],
    )
    return _pdf_bytes(pdf)


def _build_origin_declaration_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Chamber Export Attestation")
    _render_kv_lines(
        pdf,
        "CHAMBER ORIGIN DECLARATION",
        "Export Goods Provenance Record",
        [
            f"Origin Cert Ref: {f['certificate_number']}",
            f"Exporting Beneficiary: {f['beneficiary_name']}",
            f"Manufactured Country: {f['country_of_origin']}",
        ],
    )
    return _pdf_bytes(pdf)


def _build_sea_waybill_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Liner Sea Waybill")
    _render_kv_lines(
        pdf,
        "SEA WAYBILL",
        "Ocean Carrier Cargo Receipt",
        [
            f"Form Status: {f['original_or_copy'].upper()}",
            f"Waybill Ref: {f['bl_number']}",
            f"Book Ref: {f['booking_number']}",
            f"Consignor: {f['shipper_name']}",
            f"Order Party: {f['consignee_line']}",
            f"Notify Contact: {f['notify_party']}",
            f"Ship Name: {f['vessel_name']}",
            f"Voyage Code: {f['voyage_number']}",
            f"Load Harbour: {f['port_of_loading_label']} ({f['port_of_loading']})",
            f"Discharge Harbour: {f['port_of_discharge_label']} ({f['port_of_discharge']})",
        ],
    )
    table_rows = [
        (
            str(r["line_id"]),
            str(r["description"]),
            str(r["marks"]),
            str(r["packages"]),
            str(r["gross_weight_kg"]),
            str(r["measurement_cbm"]),
        )
        for r in spec["table_rows"]
    ]
    total_pkgs = sum(int(r["packages"]) for r in spec["table_rows"])
    total_cbm = sum(float(r["measurement_cbm"]) for r in spec["table_rows"])
    table_rows.append(
        ("TOTAL", "All lines", "-", str(total_pkgs), f["gross_weight_kg"], f"{total_cbm:.2f}")
    )
    _render_table(
        pdf,
        "Cargo Particulars",
        ("Line", "Description", "Marks", "Packages", "Weight KG", "Volume CBM"),
        (18, 52, 28, 22, 30, 30),
        table_rows,
    )
    return _pdf_bytes(pdf)


def _build_ocean_manifest_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Vessel Cargo Manifest")
    _render_kv_lines(
        pdf,
        "OCEAN TRANSPORT MANIFEST",
        "Deepsea Carrier Dispatch Advice",
        [
            f"Document Copy: {f['original_or_copy'].upper()}",
            f"Manifest Ref: {f['bl_number']}",
            f"Booking ID: {f['booking_number']}",
            f"Exporting Shipper: {f['shipper_name']}",
            f"Consigned Order: {f['consignee_line']}",
            f"Arrival Notify: {f['notify_party']}",
            f"Ship Name: {f['vessel_name']}",
            f"Voyage Ref: {f['voyage_number']}",
            f"Load PortCode: {f['port_of_loading_label']} ({f['port_of_loading']})",
            f"Discharge PortCode: {f['port_of_discharge_label']} ({f['port_of_discharge']})",
        ],
    )
    table_rows = [
        (
            str(r["line_id"]),
            str(r["description"]),
            str(r["marks"]),
            str(r["packages"]),
            str(r["gross_weight_kg"]),
            str(r["measurement_cbm"]),
        )
        for r in spec["table_rows"]
    ]
    total_pkgs = sum(int(r["packages"]) for r in spec["table_rows"])
    total_cbm = sum(float(r["measurement_cbm"]) for r in spec["table_rows"])
    table_rows.append(
        ("TOTAL", "Manifest sum", "-", str(total_pkgs), f["gross_weight_kg"], f"{total_cbm:.2f}")
    )
    _render_table(
        pdf,
        "Manifested Goods Schedule",
        ("Line", "Description", "Marks", "Packages", "Weight KG", "Volume CBM"),
        (18, 52, 28, 22, 30, 30),
        table_rows,
    )
    return _pdf_bytes(pdf)


def _build_container_tally_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Warehouse Dispatch Tally")
    _render_kv_lines(
        pdf,
        "CONTAINER TALLY SHEET",
        "Export Dispatch & Unit Weight Record",
        [
            f"Pack Ref: {f['packing_list_number']}",
            f"Consignor Entity: {f['beneficiary_name']}",
            f"Cargo Weight: {f['gross_weight_kg']}",
        ],
    )
    table_rows = [
        (str(r["line_id"]), str(r["description"]), str(r["gross_weight_kg"]))
        for r in spec["table_rows"]
    ]
    table_rows.append(("TOTAL", "Total Packed Weight", f["gross_weight_kg"]))
    _render_table(
        pdf,
        "Unit Load Breakdown",
        ("Line", "Description", "Gross Weight KG"),
        (25, 105, 45),
        table_rows,
    )
    return _pdf_bytes(pdf)


def _build_warehouse_receipt_pdf(spec: dict[str, Any]) -> bytes:
    f = spec["fields"]
    pdf = _new_pdf("Bonded Storage Record")
    _render_kv_lines(
        pdf,
        "WAREHOUSE RECEIPT",
        "Storage Ticket - Bonded Warehouse",
        [
            f"WR No: {f['receipt_number']}",
            f"Depositor: {f['depositor_name']}",
            f"Bonded Location: {f['storage_location']}",
        ],
    )
    return _pdf_bytes(pdf)


CORPUS_SPECS: list[dict[str, Any]] = [
    # ==================== WAVE 1 (TRAIN) ====================
    {
        "id": "sa-train-1",
        "filename": "wave1_train_sales_advice_01.pdf",
        "split": "train",
        "wave": 1,
        "layout_family": "sales_advice",
        "sector_id": "trade_finance",
        "document_type_id": "commercial_invoice",
        "fields": {
            "invoice_number": "SA-2026-1001",
            "beneficiary_name": "Northwind Trading Ltd",
            "currency": "USD",
            "invoice_total": "4200.00",
            "port_of_loading": "CAVAN",
            "port_of_loading_label": "Vancouver",
            "port_of_discharge": "SGSIN",
            "port_of_discharge_label": "Singapore",
        },
        "scored_fields": [
            "invoice_number",
            "beneficiary_name",
            "currency",
            "invoice_total",
            "port_of_loading",
            "port_of_discharge",
        ],
    },
    {
        "id": "sa-train-2",
        "filename": "wave1_train_sales_advice_02.pdf",
        "split": "train",
        "wave": 1,
        "layout_family": "sales_advice",
        "sector_id": "trade_finance",
        "document_type_id": "commercial_invoice",
        "fields": {
            "invoice_number": "SA-2026-1002",
            "beneficiary_name": "Contoso Exports GmbH",
            "currency": "EUR",
            "invoice_total": "1850.50",
            "port_of_loading": "DEHAM",
            "port_of_loading_label": "Hamburg",
            "port_of_discharge": "NLRTM",
            "port_of_discharge_label": "Rotterdam",
        },
        "scored_fields": [
            "invoice_number",
            "beneficiary_name",
            "currency",
            "invoice_total",
            "port_of_loading",
            "port_of_discharge",
        ],
    },
    {
        "id": "br-train-1",
        "filename": "wave1_train_bordereau_01.pdf",
        "split": "train",
        "wave": 1,
        "layout_family": "cargo_bordereau",
        "sector_id": "trade_finance",
        "document_type_id": "insurance_document",
        "fields": {
            "insurance_document_number": "BRD-2026-301",
            "insurer_name": "Pacific Marine Assurance PLC",
            "insured_name": "Northwind Trading Ltd",
            "currency": "USD",
            "coverage_amount": "4620.00",
            "coverage_basis_percent": "110",
        },
        "scored_fields": [
            "insurance_document_number",
            "insurer_name",
            "insured_name",
            "currency",
            "coverage_amount",
            "coverage_basis_percent",
        ],
    },
    {
        "id": "br-train-2",
        "filename": "wave1_train_bordereau_02.pdf",
        "split": "train",
        "wave": 1,
        "layout_family": "cargo_bordereau",
        "sector_id": "trade_finance",
        "document_type_id": "insurance_document",
        "fields": {
            "insurance_document_number": "BRD-2026-302",
            "insurer_name": "Atlantic Syndicate Underwriters",
            "insured_name": "Contoso Exports GmbH",
            "currency": "EUR",
            "coverage_amount": "2035.55",
            "coverage_basis_percent": "110",
        },
        "scored_fields": [
            "insurance_document_number",
            "insurer_name",
            "insured_name",
            "currency",
            "coverage_amount",
            "coverage_basis_percent",
        ],
    },
    # ==================== WAVE 2 (TRAIN) ====================
    {
        "id": "od-train-1",
        "filename": "wave2_train_origin_decl_01.pdf",
        "split": "train",
        "wave": 2,
        "layout_family": "chamber_origin_declaration",
        "sector_id": "trade_finance",
        "document_type_id": "certificate_of_origin",
        "fields": {
            "certificate_number": "COD-2026-501",
            "beneficiary_name": "Northwind Trading Ltd",
            "country_of_origin": "CANADA",
        },
        "scored_fields": [
            "certificate_number",
            "beneficiary_name",
            "country_of_origin",
        ],
    },
    {
        "id": "od-train-2",
        "filename": "wave2_train_origin_decl_02.pdf",
        "split": "train",
        "wave": 2,
        "layout_family": "chamber_origin_declaration",
        "sector_id": "trade_finance",
        "document_type_id": "certificate_of_origin",
        "fields": {
            "certificate_number": "COD-2026-502",
            "beneficiary_name": "Contoso Exports GmbH",
            "country_of_origin": "GERMANY",
        },
        "scored_fields": [
            "certificate_number",
            "beneficiary_name",
            "country_of_origin",
        ],
    },
    {
        "id": "sw-train-1",
        "filename": "wave2_train_sea_waybill_01.pdf",
        "split": "train",
        "wave": 2,
        "layout_family": "sea_waybill",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "SWB-2026-701",
            "booking_number": "BK-2026-701",
            "shipper_name": "Northwind Trading Ltd",
            "consignee_line": "TO THE ORDER OF PACIFIC TRADE BANK",
            "notify_party": "Meridian Medical Imports Pte",
            "vessel_name": "NORTHERN STAR",
            "voyage_number": "V101E",
            "port_of_loading": "CAVAN",
            "port_of_loading_label": "Vancouver",
            "port_of_discharge": "SGSIN",
            "port_of_discharge_label": "Singapore",
            "original_or_copy": "original",
            "gross_weight_kg": "1250.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Surgical gloves sterile",
                "marks": "NW-01",
                "packages": 50,
                "gross_weight_kg": "750.00",
                "measurement_cbm": "12.50",
            },
            {
                "line_id": "2",
                "description": "Exam nitrile gloves",
                "marks": "NW-02",
                "packages": 40,
                "gross_weight_kg": "500.00",
                "measurement_cbm": "8.00",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "sw-train-2",
        "filename": "wave2_train_sea_waybill_02.pdf",
        "split": "train",
        "wave": 2,
        "layout_family": "sea_waybill",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "SWB-2026-702",
            "booking_number": "BK-2026-702",
            "shipper_name": "Contoso Exports GmbH",
            "consignee_line": "TO THE ORDER OF NORDIC COMMERCE BANK",
            "notify_party": "Delta Industrial Rotterdam BV",
            "vessel_name": "RED HERRING",
            "voyage_number": "V204W",
            "port_of_loading": "DEHAM",
            "port_of_loading_label": "Hamburg",
            "port_of_discharge": "NLRTM",
            "port_of_discharge_label": "Rotterdam",
            "original_or_copy": "original",
            "gross_weight_kg": "920.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Precision steel valves",
                "marks": "CE-11",
                "packages": 20,
                "gross_weight_kg": "600.00",
                "measurement_cbm": "4.20",
            },
            {
                "line_id": "2",
                "description": "Flange couplings",
                "marks": "CE-12",
                "packages": 15,
                "gross_weight_kg": "320.00",
                "measurement_cbm": "2.10",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    # ==================== WAVE 3 (TRAIN) ====================
    {
        "id": "om-train-1",
        "filename": "wave3_train_ocean_manifest_01.pdf",
        "split": "train",
        "wave": 3,
        "layout_family": "ocean_manifest",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "OMN-2026-801",
            "booking_number": "MBK-2026-801",
            "shipper_name": "Alpine Dairy AG",
            "consignee_line": "TO THE ORDER OF HELVETIA TRADE BANK",
            "notify_party": "Harbor Spices Pte",
            "vessel_name": "MAPLE LEAF",
            "voyage_number": "VY301",
            "port_of_loading": "FRLEH",
            "port_of_loading_label": "Le Havre",
            "port_of_discharge": "USNYC",
            "port_of_discharge_label": "New York",
            "original_or_copy": "original",
            "gross_weight_kg": "640.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Aged alpine cheese wheels",
                "marks": "AD-01",
                "packages": 30,
                "gross_weight_kg": "400.00",
                "measurement_cbm": "5.00",
            },
            {
                "line_id": "2",
                "description": "Cultured butter blocks",
                "marks": "AD-02",
                "packages": 20,
                "gross_weight_kg": "240.00",
                "measurement_cbm": "3.00",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "om-train-2",
        "filename": "wave3_train_ocean_manifest_02.pdf",
        "split": "train",
        "wave": 3,
        "layout_family": "ocean_manifest",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "OMN-2026-802",
            "booking_number": "MBK-2026-802",
            "shipper_name": "Baltic Timber Oy",
            "consignee_line": "TO THE ORDER OF BALTIC MERCHANT BANK",
            "notify_party": "Sterling Joinery UK Ltd",
            "vessel_name": "CORAL QUEEN",
            "voyage_number": "VY309",
            "port_of_loading": "KRPUS",
            "port_of_loading_label": "Busan",
            "port_of_discharge": "GBFXT",
            "port_of_discharge_label": "Felixstowe",
            "original_or_copy": "original",
            "gross_weight_kg": "1500.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Kiln dried birch lumber",
                "marks": "BT-01",
                "packages": 60,
                "gross_weight_kg": "1000.00",
                "measurement_cbm": "18.00",
            },
            {
                "line_id": "2",
                "description": "Laminated spruce beams",
                "marks": "BT-02",
                "packages": 25,
                "gross_weight_kg": "500.00",
                "measurement_cbm": "9.50",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "ct-train-1",
        "filename": "wave3_train_container_tally_01.pdf",
        "split": "train",
        "wave": 3,
        "layout_family": "container_tally",
        "sector_id": "trade_finance",
        "document_type_id": "packing_list",
        "fields": {
            "packing_list_number": "PS-2026-901",
            "beneficiary_name": "Northwind Trading Ltd",
            "gross_weight_kg": "1250.00",
        },
        "table_rows": [
            {"line_id": "1", "description": "Surgical gloves sterile", "gross_weight_kg": "750.00"},
            {"line_id": "2", "description": "Exam nitrile gloves", "gross_weight_kg": "500.00"},
        ],
        "scored_fields": ["packing_list_number", "beneficiary_name", "gross_weight_kg"],
    },
    {
        "id": "ct-train-2",
        "filename": "wave3_train_container_tally_02.pdf",
        "split": "train",
        "wave": 3,
        "layout_family": "container_tally",
        "sector_id": "trade_finance",
        "document_type_id": "packing_list",
        "fields": {
            "packing_list_number": "PS-2026-902",
            "beneficiary_name": "Contoso Exports GmbH",
            "gross_weight_kg": "920.00",
        },
        "table_rows": [
            {"line_id": "1", "description": "Precision steel valves", "gross_weight_kg": "600.00"},
            {"line_id": "2", "description": "Flange couplings", "gross_weight_kg": "320.00"},
        ],
        "scored_fields": ["packing_list_number", "beneficiary_name", "gross_weight_kg"],
    },
    # ==================== HELDOUT EVALUATION SET (12 PDFs across all 6 families) ====================
    # Note: The "-h1" documents for commercial_invoice, insurance_document, certificate_of_origin,
    # bill_of_lading (sea_waybill), and packing_list form a cohesive 5-document Letter of Credit packet!
    {
        "id": "sa-heldout-1",
        "filename": "heldout_sales_advice_01.pdf",
        "split": "heldout",
        "lc_packet_role": "commercial_invoice",
        "layout_family": "sales_advice",
        "sector_id": "trade_finance",
        "document_type_id": "commercial_invoice",
        "fields": {
            "invoice_number": "SA-2026-2001",
            "beneficiary_name": "Northwind Trading Ltd",
            "currency": "USD",
            "invoice_total": "5000.00",
            "port_of_loading": "CAVAN",
            "port_of_loading_label": "Vancouver",
            "port_of_discharge": "SGSIN",
            "port_of_discharge_label": "Singapore",
        },
        "scored_fields": [
            "invoice_number",
            "beneficiary_name",
            "currency",
            "invoice_total",
            "port_of_loading",
            "port_of_discharge",
        ],
    },
    {
        "id": "sa-heldout-2",
        "filename": "heldout_sales_advice_02.pdf",
        "split": "heldout",
        "layout_family": "sales_advice",
        "sector_id": "trade_finance",
        "document_type_id": "commercial_invoice",
        "fields": {
            "invoice_number": "SA-2026-2002",
            "beneficiary_name": "Prairie Grain Co",
            "currency": "CAD",
            "invoice_total": "3100.00",
            "port_of_loading": "CAVAN",
            "port_of_loading_label": "Vancouver",
            "port_of_discharge": "USHOU",
            "port_of_discharge_label": "Houston",
        },
        "scored_fields": [
            "invoice_number",
            "beneficiary_name",
            "currency",
            "invoice_total",
            "port_of_loading",
            "port_of_discharge",
        ],
    },
    {
        "id": "br-heldout-1",
        "filename": "heldout_bordereau_01.pdf",
        "split": "heldout",
        "lc_packet_role": "insurance_document",
        "layout_family": "cargo_bordereau",
        "sector_id": "trade_finance",
        "document_type_id": "insurance_document",
        "fields": {
            "insurance_document_number": "BRD-2026-401",
            "insurer_name": "Pacific Marine Assurance PLC",
            "insured_name": "Northwind Trading Ltd",
            "currency": "USD",
            "coverage_amount": "5500.00",
            "coverage_basis_percent": "110",
        },
        "scored_fields": [
            "insurance_document_number",
            "insurer_name",
            "insured_name",
            "currency",
            "coverage_amount",
            "coverage_basis_percent",
        ],
    },
    {
        "id": "br-heldout-2",
        "filename": "heldout_bordereau_02.pdf",
        "split": "heldout",
        "layout_family": "cargo_bordereau",
        "sector_id": "trade_finance",
        "document_type_id": "insurance_document",
        "fields": {
            "insurance_document_number": "BRD-2026-402",
            "insurer_name": "Lloyd Maritime Cover Syndicate",
            "insured_name": "Prairie Grain Co",
            "currency": "CAD",
            "coverage_amount": "3410.00",
            "coverage_basis_percent": "110",
        },
        "scored_fields": [
            "insurance_document_number",
            "insurer_name",
            "insured_name",
            "currency",
            "coverage_amount",
            "coverage_basis_percent",
        ],
    },
    {
        "id": "od-heldout-1",
        "filename": "heldout_origin_decl_01.pdf",
        "split": "heldout",
        "lc_packet_role": "certificate_of_origin",
        "layout_family": "chamber_origin_declaration",
        "sector_id": "trade_finance",
        "document_type_id": "certificate_of_origin",
        "fields": {
            "certificate_number": "COD-2026-601",
            "beneficiary_name": "Northwind Trading Ltd",
            "country_of_origin": "CANADA",
        },
        "scored_fields": [
            "certificate_number",
            "beneficiary_name",
            "country_of_origin",
        ],
    },
    {
        "id": "od-heldout-2",
        "filename": "heldout_origin_decl_02.pdf",
        "split": "heldout",
        "layout_family": "chamber_origin_declaration",
        "sector_id": "trade_finance",
        "document_type_id": "certificate_of_origin",
        "fields": {
            "certificate_number": "COD-2026-602",
            "beneficiary_name": "Prairie Grain Co",
            "country_of_origin": "CANADA",
        },
        "scored_fields": [
            "certificate_number",
            "beneficiary_name",
            "country_of_origin",
        ],
    },
    {
        "id": "sw-heldout-1",
        "filename": "heldout_sea_waybill_01.pdf",
        "split": "heldout",
        "lc_packet_role": "bill_of_lading",
        "layout_family": "sea_waybill",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "SWB-2026-751",
            "booking_number": "BK-2026-751",
            "shipper_name": "Northwind Trading Ltd",
            "consignee_line": "TO THE ORDER OF SINGAPORE COMMERCE BANK",
            "notify_party": "Lion City Medical Supplies Pte",
            "vessel_name": "IRONBOUND",
            "voyage_number": "V501E",
            "port_of_loading": "CAVAN",
            "port_of_loading_label": "Vancouver",
            "port_of_discharge": "SGSIN",
            "port_of_discharge_label": "Singapore",
            "original_or_copy": "original",
            "gross_weight_kg": "1250.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Surgical gloves sterile",
                "marks": "NW-01",
                "packages": 50,
                "gross_weight_kg": "750.00",
                "measurement_cbm": "12.50",
            },
            {
                "line_id": "2",
                "description": "Exam nitrile gloves",
                "marks": "NW-02",
                "packages": 40,
                "gross_weight_kg": "500.00",
                "measurement_cbm": "8.00",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "sw-heldout-2",
        "filename": "heldout_sea_waybill_02.pdf",
        "split": "heldout",
        "layout_family": "sea_waybill",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "SWB-2026-752",
            "booking_number": "BK-2026-752",
            "shipper_name": "Prairie Grain Co",
            "consignee_line": "TO THE ORDER OF GULF COAST BANK",
            "notify_party": "Texan Milling Corp",
            "vessel_name": "SILVER CURRENT",
            "voyage_number": "V508S",
            "port_of_loading": "CAVAN",
            "port_of_loading_label": "Vancouver",
            "port_of_discharge": "USHOU",
            "port_of_discharge_label": "Houston",
            "original_or_copy": "original",
            "gross_weight_kg": "1800.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Hard red spring wheat",
                "marks": "PG-10",
                "packages": 60,
                "gross_weight_kg": "1200.00",
                "measurement_cbm": "15.00",
            },
            {
                "line_id": "2",
                "description": "Malting barley sacks",
                "marks": "PG-11",
                "packages": 30,
                "gross_weight_kg": "600.00",
                "measurement_cbm": "7.50",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "om-heldout-1",
        "filename": "heldout_ocean_manifest_01.pdf",
        "split": "heldout",
        "layout_family": "ocean_manifest",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "OMN-2026-851",
            "booking_number": "MBK-2026-851",
            "shipper_name": "Wayne Imports Ltd",
            "consignee_line": "TO THE ORDER OF ATLANTIC CLEARING BANK",
            "notify_party": "Gotham Distribution LLC",
            "vessel_name": "GREEN ISTHMUS",
            "voyage_number": "VY401",
            "port_of_loading": "FRLEH",
            "port_of_loading_label": "Le Havre",
            "port_of_discharge": "USHOU",
            "port_of_discharge_label": "Houston",
            "original_or_copy": "original",
            "gross_weight_kg": "880.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Optical sensor assemblies",
                "marks": "WI-01",
                "packages": 25,
                "gross_weight_kg": "520.00",
                "measurement_cbm": "6.00",
            },
            {
                "line_id": "2",
                "description": "Carbon fiber housings",
                "marks": "WI-02",
                "packages": 18,
                "gross_weight_kg": "360.00",
                "measurement_cbm": "4.50",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "om-heldout-2",
        "filename": "heldout_ocean_manifest_02.pdf",
        "split": "heldout",
        "layout_family": "ocean_manifest",
        "sector_id": "trade_finance",
        "document_type_id": "bill_of_lading",
        "fields": {
            "bl_number": "OMN-2026-852",
            "booking_number": "MBK-2026-852",
            "shipper_name": "Oscorp Marine Korea",
            "consignee_line": "TO THE ORDER OF THAMES COMMERCIAL BANK",
            "notify_party": "Albion Logistics PLC",
            "vessel_name": "BLUE HORIZON",
            "voyage_number": "VY409",
            "port_of_loading": "KRPUS",
            "port_of_loading_label": "Busan",
            "port_of_discharge": "GBFXT",
            "port_of_discharge_label": "Felixstowe",
            "original_or_copy": "original",
            "gross_weight_kg": "1420.00",
        },
        "table_rows": [
            {
                "line_id": "1",
                "description": "Lithium battery racks",
                "marks": "OM-01",
                "packages": 40,
                "gross_weight_kg": "920.00",
                "measurement_cbm": "11.00",
            },
            {
                "line_id": "2",
                "description": "Power inverter modules",
                "marks": "OM-02",
                "packages": 20,
                "gross_weight_kg": "500.00",
                "measurement_cbm": "6.50",
            },
        ],
        "scored_fields": [
            "bl_number",
            "booking_number",
            "shipper_name",
            "notify_party",
            "vessel_name",
            "voyage_number",
            "port_of_loading",
            "port_of_discharge",
            "gross_weight_kg",
        ],
    },
    {
        "id": "ct-heldout-1",
        "filename": "heldout_container_tally_01.pdf",
        "split": "heldout",
        "lc_packet_role": "packing_list",
        "layout_family": "container_tally",
        "sector_id": "trade_finance",
        "document_type_id": "packing_list",
        "fields": {
            "packing_list_number": "PS-2026-951",
            "beneficiary_name": "Northwind Trading Ltd",
            "gross_weight_kg": "1250.00",
        },
        "table_rows": [
            {"line_id": "1", "description": "Surgical gloves sterile", "gross_weight_kg": "750.00"},
            {"line_id": "2", "description": "Exam nitrile gloves", "gross_weight_kg": "500.00"},
        ],
        "scored_fields": ["packing_list_number", "beneficiary_name", "gross_weight_kg"],
    },
    {
        "id": "ct-heldout-2",
        "filename": "heldout_container_tally_02.pdf",
        "split": "heldout",
        "layout_family": "container_tally",
        "sector_id": "trade_finance",
        "document_type_id": "packing_list",
        "fields": {
            "packing_list_number": "PS-2026-952",
            "beneficiary_name": "Prairie Grain Co",
            "gross_weight_kg": "1800.00",
        },
        "table_rows": [
            {"line_id": "1", "description": "Hard red spring wheat", "gross_weight_kg": "1200.00"},
            {"line_id": "2", "description": "Malting barley sacks", "gross_weight_kg": "600.00"},
        ],
        "scored_fields": ["packing_list_number", "beneficiary_name", "gross_weight_kg"],
    },
]

SPECIAL_SPECS: dict[str, Any] = {
    "unmodeled_warehouse_receipt": {
        "id": "wr-unmodeled-1",
        "filename": "special_unmodeled_warehouse_receipt.pdf",
        "document_type_id": "warehouse_receipt",
        "fields": {
            "receipt_number": "WR-2026-9901",
            "depositor_name": "Baltic Timber Oy",
            "storage_location": "Bonded Bay 14-B",
        },
    },
    "multipage_combined_lc_packet": {
        "id": "lc-combined-3page",
        "filename": "special_multipage_combined_lc_packet.pdf",
        "component_ids": ["sa-heldout-1", "sw-heldout-1", "ct-heldout-1"],
        "expected_segments": [
            {"document_type_id": "commercial_invoice", "pages": [1]},
            {"document_type_id": "bill_of_lading", "pages": [2]},
            {"document_type_id": "packing_list", "pages": [3]},
        ],
    },
}

_BUILDERS = {
    "sales_advice": _build_sales_advice_pdf,
    "cargo_bordereau": _build_bordereau_pdf,
    "chamber_origin_declaration": _build_origin_declaration_pdf,
    "sea_waybill": _build_sea_waybill_pdf,
    "ocean_manifest": _build_ocean_manifest_pdf,
    "container_tally": _build_container_tally_pdf,
}


def generate_all(out_dir: Path = OUT_DEFAULT, manifest_path: Path = MANIFEST_DEFAULT) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered_bytes: dict[str, bytes] = {}
    for spec in CORPUS_SPECS:
        builder = _BUILDERS[spec["layout_family"]]
        pdf_data = builder(spec)
        rendered_bytes[spec["id"]] = pdf_data
        (out_dir / spec["filename"]).write_bytes(pdf_data)

    wr_spec = SPECIAL_SPECS["unmodeled_warehouse_receipt"]
    wr_bytes = _build_warehouse_receipt_pdf(wr_spec)
    (out_dir / wr_spec["filename"]).write_bytes(wr_bytes)

    comb_spec = SPECIAL_SPECS["multipage_combined_lc_packet"]
    writer = PdfWriter()
    for comp_id in comb_spec["component_ids"]:
        reader = PdfReader(io.BytesIO(rendered_bytes[comp_id]))
        for page in reader.pages:
            writer.add_page(page)
    comb_buf = io.BytesIO()
    writer.write(comb_buf)
    (out_dir / comb_spec["filename"]).write_bytes(comb_buf.getvalue())

    manifest = {
        "name": "continual-learning-full-pipeline-pdf-corpus",
        "description": (
            "24 single-document real PDFs (12 train across 3 waves, 12 held-out across 6 layout families "
            "and 5 modeled trade-finance document types), plus 1 multi-page combined LC packet PDF (3 pages) "
            "and 1 unmodeled Bonded Warehouse Receipt PDF."
        ),
        "pdf_directory": str(out_dir),
        "documents": CORPUS_SPECS,
        "special_documents": SPECIAL_SPECS,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_DEFAULT)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_DEFAULT)
    args = parser.parse_args()
    manifest = generate_all(args.out, args.manifest)
    print(
        f"Generated {len(manifest['documents'])} single-doc PDFs + "
        f"{len(manifest['special_documents'])} special PDFs in {args.out}"
    )


if __name__ == "__main__":
    main()

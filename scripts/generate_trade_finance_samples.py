#!/usr/bin/env python3
"""Deterministically generate Trade Finance sample documents as canonical parse-artifact JSON.

These samples are the git-safe, text-only stand-ins for the bulk document stack that lives
outside the repo (e.g. the Coforge TF zip in Drive). Each file is a canonical parse artifact
the pipeline accepts directly (media type application/vnd.idp.parse+json), so a run needs no
PDF/Docling step. Output is byte-identical for a given --seed on Windows and macOS.

Usage:
    # Small committed set (checked into samples/trade_finance/):
    uv run python scripts/generate_trade_finance_samples.py --count 24 --seed 1 \
        --out samples/trade_finance --manifest samples/trade_finance/manifest.json

    # Large volume for a scale run (write to a gitignored folder):
    uv run python scripts/generate_trade_finance_samples.py --count 2500 --seed 7 \
        --out .data/trade_finance_samples
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

# Marker-driven doctypes with an executable binding. SECTOR maps each to its pack sector.
SECTOR = {
    "commercial_invoice": "trade_finance",
    "insurance_document": "trade_finance",
    "certificate_of_origin": "trade_finance",
    "bill_of_lading": "trade_finance",
    "packing_list": "trade_finance",
}

BENEFICIARIES = [
    "MERIDIAN TEXTILE LTD", "AURORA TRADING CO", "BLUEWATER EXPORTS PVT LTD",
    "CRESCENT GARMENTS LLC", "DELTA COMMODITIES INC", "EVERGREEN SHIPPERS LTD",
]
INSURERS = ["HARBOR MARINE INSURANCE CO", "ATLANTIC UNDERWRITERS LTD", "PACIFIC CARGO ASSURANCE"]
VESSELS = ["MV NORTHERN STAR", "MV PACIFIC DAWN", "MV ATLANTIC CREST", "MV INDIAN OCEAN"]
PORTS = [
    ("CHENNAI, INDIA", "INMAA"), ("MUMBAI, INDIA", "INNSA"), ("LOS ANGELES, USA", "USLAX"),
    ("ROTTERDAM, NL", "NLRTM"), ("HAMBURG, DE", "DEHAM"), ("SINGAPORE", "SGSIN"),
    ("PORT KLANG, MALAYSIA", "MYPKG"), ("VANCOUVER, CANADA", "CAVAN"),
]
COUNTRIES = ["INDIA", "VIETNAM", "BANGLADESH", "TURKEY", "CHINA", "MALAYSIA"]

# Commodity themes mirror the real Coforge TF corpus (doc packs are organized by commodity).
# Each theme pins a goods description, HS code, and exporter so a sample reads coherently.
COMMODITIES = [
    {"goods": "SURGICAL GLOVES, LATEX (POWDER-FREE)", "hs": "401519", "exporter": "MEDGLOVE MANUFACTURING SDN BHD"},
    {"goods": "RAW COTTON, GINNED", "hs": "520100", "exporter": "MERIDIAN TEXTILE LTD"},
    {"goods": "COCOA BUTTER, NATURAL", "hs": "180400", "exporter": "DELTA COMMODITIES INC"},
    {"goods": "BLACK TEA, LOOSE LEAF", "hs": "090230", "exporter": "EVERGREEN SHIPPERS LTD"},
    {"goods": "FROZEN SEAFOOD, SHRIMP", "hs": "030617", "exporter": "BLUEWATER EXPORTS PVT LTD"},
    {"goods": "STEEL COILS, COLD-ROLLED", "hs": "720839", "exporter": "AURORA TRADING CO"},
]
GOODS = [c["goods"] for c in COMMODITIES]
TERMS_OF_PAYMENT = ["L/C at Sight", "L/C 30 Days", "L/C 60 Days", "Documents against Payment"]
SWIFT_CODES = ["MBBEMYKL", "HSBCINBB", "CITIUS33", "DEUTDEFF", "SCBLSGSG"]


def _deal(rng: random.Random, index: int) -> dict:
    """A coherent per-document deal context (commodity, parties, cross-reference numbers)."""
    commodity = rng.choice(COMMODITIES)
    return {
        "commodity": commodity,
        "exporter": commodity["exporter"],
        "buyer": rng.choice(BENEFICIARIES),
        "bl_no": f"BL-2026-{3000 + index}",
        "invoice_no": f"INV-2026-{1000 + index}",
        "pl_no": f"PL-2026-{1000 + index}",
        "incoterm": rng.choice(["CIF", "FOB", "CFR", "EXW"]),
        "payment": rng.choice(TERMS_OF_PAYMENT),
        "swift": rng.choice(SWIFT_CODES),
    }


def _page(width: int = 1000, height: int = 1200) -> dict:
    return {"page_number": 1, "width": width, "height": height,
            "coordinate_system": "image_pixels", "rotation": 0}


def _text(element_id: str, y: int, text: str) -> dict:
    return {"element_id": element_id, "page": 1, "bbox": [50, y, 950, y + 36],
            "kind": "text_block", "text": text}


def _sha256(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def _artifact(doctype: str, index: int, elements: list[dict]) -> dict:
    key = f"tf-{doctype}-{index:05d}"
    return {
        "artifact_id": f"parse-sample-{key}",
        "source_artifact_id": f"source-sample-{key}",
        "source_sha256": _sha256(key),
        "pages": [_page()],
        "elements": elements,
    }


def gen_commercial_invoice(rng: random.Random, index: int, flaw: str | None) -> dict:
    deal = _deal(rng, index)
    (lcity, lcode), (dcity, dcode) = rng.sample(PORTS, 2)
    total = f"{rng.randint(5, 95) * 1000 + rng.randint(0, 999)}.00"
    # Contract-matching lines (declarative extractor reads these by element id) come first.
    rows = [
        _text("inv_e01", 50, f"Invoice No: {deal['invoice_no']}"),
        _text("inv_e02", 110, f"Seller / Beneficiary: {deal['exporter']}"),
        _text("inv_e03", 170, "Currency: USD"),
        _text("inv_e04", 230, f"Invoice Total: USD {total}"),
        _text("inv_e05", 290, f"Port of Loading: {lcity} ({lcode})"),
        _text("inv_e06", 350, f"Port of Discharge: {dcity} ({dcode})"),
    ]
    if flaw == "missing_field":  # drop the invoice total -> extraction exception / review
        rows.pop(3)
    # Realistic, non-extracted context mirroring the real corpus (ignored by the contract).
    rows += [
        _text("inv_x01", 410, f"Buyer: {deal['buyer']}"),
        _text("inv_x02", 470, f"Terms of Payment: {deal['payment']}"),
        _text("inv_x03", 530, f"Terms of Delivery: {deal['incoterm']} {dcity} (Incoterms 2020)"),
        _text("inv_x04", 590, f"Description of Goods: {deal['commodity']['goods']}  HS Code: {deal['commodity']['hs']}"),
        _text("inv_x05", 650, f"SWIFT Code: {deal['swift']}"),
    ]
    return _artifact("commercial_invoice", index, rows)


def gen_insurance_document(rng: random.Random, index: int, flaw: str | None) -> dict:
    deal = _deal(rng, index)
    rows = [
        _text("ins_e01", 50, f"Policy / Certificate No: MAR-2026-{7000 + index}"),
        _text("ins_e02", 110, f"Insurer: {rng.choice(INSURERS)}"),
        _text("ins_e03", 170, f"Insured / Beneficiary: {deal['buyer']}"),
        _text("ins_e04", 230, "Currency: USD"),
        _text("ins_e05", 290, f"Sum Insured: USD {rng.randint(6, 99) * 1000}.00"),
        _text("ins_e06", 350, "Coverage Basis: 110.00% of invoice value"),
    ]
    if flaw == "missing_field":
        rows.pop(4)
    rows += [
        _text("ins_x01", 410, "Risks Covered: Institute Cargo Clauses (A)"),
        _text("ins_x02", 470, f"Carrying Vessel: {rng.choice(VESSELS)}"),
        _text("ins_x03", 530, f"Subject-matter Insured: {deal['commodity']['goods']}"),
    ]
    return _artifact("insurance_document", index, rows)


def gen_certificate_of_origin(rng: random.Random, index: int, flaw: str | None) -> dict:
    deal = _deal(rng, index)
    elements = [
        _text("coa_e01", 50, f"Certificate No: COO-2026-{4000 + index}"),
        _text("coa_e02", 110, f"Exporter / Beneficiary: {deal['exporter']}"),
        _text("coa_e03", 170, f"Country of Origin: {rng.choice(COUNTRIES)}"),
        {"element_id": "coa_e04", "page": 1, "bbox": [50, 230, 90, 270],
         "kind": "mark_region", "text": "Origin Criterion A",
         "mark_state": "ambiguous" if flaw == "ambiguous_mark" else "checked", "confidence": 0.98},
        {"element_id": "coa_e05", "page": 1, "bbox": [650, 900, 900, 1080],
         "kind": "signature_region", "text": "PRESENT"},
        _text("coa_x01", 410, f"Consignee: {deal['buyer']}"),
        _text("coa_x02", 470, f"Description of Goods: {deal['commodity']['goods']}  HS Code: {deal['commodity']['hs']}"),
        _text("coa_x03", 530, f"Transport Document No: {deal['bl_no']}"),
    ]
    return _artifact("certificate_of_origin", index, elements)


def gen_bill_of_lading(rng: random.Random, index: int, flaw: str | None) -> dict:
    deal = _deal(rng, index)
    (lcity, lcode), (dcity, dcode) = rng.sample(PORTS, 2)
    good = deal["commodity"]["goods"]
    vessel = rng.choice(VESSELS)
    voyage = f"V-{rng.randint(10, 99)}"
    packages = rng.randint(50, 500)
    gross_kg = f"{rng.randint(1, 20) * 1000}.00"
    cbm = f"{rng.randint(10, 80)}.00"
    elements = [
        _text("doc_e01", 50, "MERIDIAN FORWARDING LTD"),
        _text("doc_e02", 110, "HOUSE BILL OF LADING — ORIGINAL"),
        _text("doc_e03", 170, f"B/L No: {deal['bl_no']}"),
        _text("doc_e04", 230, f"Booking No: BKG-{90000 + index}"),
        _text("doc_e05", 290, f"Shipper: {deal['exporter']}, Export Division"),
        _text("doc_e06", 350, "Consignee: TO THE ORDER OF"),
        _text("doc_e07", 410, f"Notify Party: {deal['buyer']}, Trade Operations"),
        _text("doc_e08", 470, f"Vessel: {vessel}    Voyage: {voyage}"),
        _text("doc_e09", 530, f"Port of Loading: {lcity} ({lcode})    Port of Discharge: {dcity} ({dcode})"),
        {"element_id": "doc_e10", "page": 1, "bbox": [50, 600, 950, 780], "kind": "table", "rows": [
            {"cells": [
                {"cell_id": f"bl{index}h1", "text": "LINE", "bbox": [50, 600, 120, 640], "row_type": "header"},
                {"cell_id": f"bl{index}h2", "text": "DESCRIPTION", "bbox": [120, 600, 480, 640], "row_type": "header"},
                {"cell_id": f"bl{index}h3", "text": "MARKS", "bbox": [480, 600, 580, 640], "row_type": "header"},
                {"cell_id": f"bl{index}h4", "text": "PACKAGES", "bbox": [580, 600, 680, 640], "row_type": "header"},
                {"cell_id": f"bl{index}h5", "text": "GROSS WEIGHT KG", "bbox": [680, 600, 830, 640], "row_type": "header"},
                {"cell_id": f"bl{index}h6", "text": "MEAS. CBM", "bbox": [830, 600, 950, 640], "row_type": "header"}]},
            {"cells": [
                {"cell_id": f"bl{index}r1", "text": "1", "bbox": [50, 640, 120, 700]},
                {"cell_id": f"bl{index}r2", "text": good, "bbox": [120, 640, 480, 700]},
                {"cell_id": f"bl{index}r3", "text": f"MK-{index}", "bbox": [480, 640, 580, 700]},
                {"cell_id": f"bl{index}r4", "text": str(packages), "bbox": [580, 640, 680, 700]},
                {"cell_id": f"bl{index}r5", "text": gross_kg, "bbox": [680, 640, 830, 700]},
                {"cell_id": f"bl{index}r6", "text": cbm, "bbox": [830, 640, 950, 700]}]},
            {"cells": [
                {"cell_id": f"bl{index}t1", "text": "TOTAL", "bbox": [50, 700, 120, 750], "row_type": "total"},
                {"cell_id": f"bl{index}t2", "text": "TOTAL", "bbox": [120, 700, 480, 750], "row_type": "total"},
                {"cell_id": f"bl{index}t3", "text": "-", "bbox": [480, 700, 580, 750], "row_type": "total"},
                {"cell_id": f"bl{index}t4", "text": str(packages), "bbox": [580, 700, 680, 750], "row_type": "total"},
                {"cell_id": f"bl{index}t5", "text": gross_kg, "bbox": [680, 700, 830, 750], "row_type": "total"},
                {"cell_id": f"bl{index}t6", "text": cbm, "bbox": [830, 700, 950, 750], "row_type": "total"}]},
        ]},
        _text("doc_e11", 800, f"Packing List No: {deal['pl_no']}  Terms of Sale: {deal['incoterm']} (2020)"),
        {"element_id": "doc_e12", "page": 1, "bbox": [650, 900, 900, 1080],
         "kind": "signature_region", "text": "PRESENT"},
    ]
    return _artifact("bill_of_lading", index, elements)


def gen_packing_list(rng: random.Random, index: int, flaw: str | None) -> dict:
    deal = _deal(rng, index)
    g1, g2 = rng.sample(GOODS, 2)
    w1, w2 = rng.randint(2, 50) * 100 + 0.0, rng.randint(2, 50) * 100 + 3.0
    total = f"{w1 + w2:.2f}"
    elements = [
        _text("pl_e01", 50, f"Packing List No: {deal['pl_no']}"),
        _text("pl_e02", 110, f"Beneficiary: {deal['exporter']}"),
        _text("pl_e03", 170, f"Total Cartons: {rng.randint(50, 500)} CARTONS, Gross Weight follows"),
        {"element_id": "pl_e04", "page": 1, "bbox": [50, 220, 950, 420], "kind": "table", "rows": [
            {"cells": [
                {"cell_id": f"pl{index}h1", "text": "LINE", "bbox": [50, 220, 100, 250], "row_type": "header"},
                {"cell_id": f"pl{index}h2", "text": "DESCRIPTION", "bbox": [100, 220, 650, 250], "row_type": "header"},
                {"cell_id": f"pl{index}h3", "text": "GROSS KG", "bbox": [650, 220, 800, 250], "row_type": "header"}]},
            {"cells": [
                {"cell_id": f"pl{index}r1", "text": "1", "bbox": [50, 250, 100, 290]},
                {"cell_id": f"pl{index}r2", "text": g1, "bbox": [100, 250, 650, 290]},
                {"cell_id": f"pl{index}r3", "text": f"{w1:.2f}", "bbox": [650, 250, 800, 290]}]},
            {"cells": [
                {"cell_id": f"pl{index}r4", "text": "2", "bbox": [50, 290, 100, 330]},
                {"cell_id": f"pl{index}r5", "text": g2, "bbox": [100, 290, 650, 330]},
                {"cell_id": f"pl{index}r6", "text": f"{w2:.2f}", "bbox": [650, 290, 800, 330]}]},
            {"cells": [
                {"cell_id": f"pl{index}t1", "text": "TOTAL", "bbox": [50, 330, 650, 370], "row_type": "total"},
                {"cell_id": f"pl{index}t2", "text": total, "bbox": [650, 330, 800, 370], "row_type": "total"}]},
        ]},
    ]
    return _artifact("packing_list", index, elements)


GENERATORS = {
    "commercial_invoice": gen_commercial_invoice,
    "insurance_document": gen_insurance_document,
    "certificate_of_origin": gen_certificate_of_origin,
    "bill_of_lading": gen_bill_of_lading,
    "packing_list": gen_packing_list,
}
# A deliberate minority of each run carries a flaw so the pipeline's review/exception paths are exercised.
FLAWS = {
    "commercial_invoice": "missing_field",
    "insurance_document": "missing_field",
    "certificate_of_origin": "ambiguous_mark",
    "bill_of_lading": None,
    "packing_list": None,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=24, help="total number of sample documents")
    parser.add_argument("--seed", type=int, default=1, help="deterministic seed")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--manifest", type=Path, help="optional manifest JSON (id, type, sha256)")
    parser.add_argument("--flaw-ratio", type=float, default=0.15,
                        help="fraction of docs that carry a deliberate flaw (0..1)")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    doctypes = list(GENERATORS)
    manifest: list[dict] = []
    for index in range(1, args.count + 1):
        doctype = doctypes[(index - 1) % len(doctypes)]
        flaw = FLAWS[doctype] if rng.random() < args.flaw_ratio else None
        artifact = GENERATORS[doctype](rng, index, flaw)
        name = f"tf_{doctype}_{index:05d}.json"
        (args.out / name).write_text(json.dumps(artifact, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        manifest.append({"file": name, "sector_id": SECTOR[doctype], "document_type_id": doctype,
                         "source_sha256": artifact["source_sha256"], "flaw": flaw})

    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps({"seed": args.seed, "count": args.count, "samples": manifest},
                                            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"written": len(manifest), "out": str(args.out), "seed": args.seed}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

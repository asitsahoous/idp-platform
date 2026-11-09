"""Central document-type taxonomy for classification coverage and onboarding.

This registry is the single source of truth for every trade-finance document type the
platform can recognize. It is deliberately data, not pinned contract: classification
markers live here (outside type packs) so the recognizable universe can grow without
touching any pinned type-snapshot digest, exactly like the existing marker rules.

Two capability levels, mirroring the `documentary_credit` precedent:

- ``status="modeled"``   the type has an executable extraction binding (see
  ``domains.registry._BINDINGS``); it can be classified AND extracted.
- ``status="recognized"`` the type is classified and routed for review only; it has no
  extraction pack yet. New types discovered in production enter here first, then graduate
  to ``modeled`` once an onboarding candidate is approved and a pack is scaffolded.

Adding a type is a single entry below. The learning plane (see ``propose_document_type``
in ``runtime.packet_stages`` and ``scripts/scaffold_document_type.py``) turns an unknown
document plus its observed element kinds into a reviewable onboarding candidate and a pack
skeleton, so the harness, cells, and element skills can start learning the new type.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from idp_platform.contracts.domain import ElementKind


@dataclass(frozen=True, slots=True)
class DocumentTypeProfile:
    type_id: str
    display_name: str
    sector_id: str
    status: str  # "modeled" | "recognized"
    # Discriminating classifier markers (regex, matched case-insensitively over page text).
    markers: tuple[str, ...]
    # Common filename/title spellings seen in the real corpus, used to align variants.
    aliases: tuple[str, ...] = ()
    # Element kinds typically present; a hint for onboarding/scaffolding, not a contract.
    typical_elements: tuple[ElementKind, ...] = ()
    family: str = "other"


def _p(type_id, display_name, status, markers, *, sector_id="trade_finance",
       aliases=(), typical_elements=(), family="other") -> DocumentTypeProfile:
    return DocumentTypeProfile(type_id, display_name, sector_id, status, tuple(markers),
                               tuple(aliases), tuple(typical_elements), family)


# NOTE: markers for the six currently-modeled/recognized types are copied verbatim from the
# historical rule set so classification behavior for existing fixtures is unchanged.
_PROFILES: tuple[DocumentTypeProfile, ...] = (
    # ---- Modeled (extraction packs exist) ----
    _p("commercial_invoice", "Commercial Invoice", "modeled",
       (r"invoice no", r"invoice total", r"\bseller\b", r"commercial invoice"),
       aliases=("commercial invoice", "tax invoice", "final invoice", "invoice"),
       typical_elements=("Text", "Table", "Derived"), family="commercial"),
    _p("bill_of_lading", "Bill of Lading", "modeled",
       (r"bill of lading", r"b/l no", r"notify party", r"\bvessel\b", r"\bconsignee\b"),
       aliases=("bill of lading", "bill of landing", "master bill of lading"),
       typical_elements=("Text", "Table", "Derived", "Presence"), family="transport"),
    _p("packing_list", "Packing List", "modeled",
       (r"packing list", r"\bbeneficiary\b", r"gross weight", r"\bcartons?\b"),
       aliases=("packing list", "packing & weight list", "container packing list"),
       typical_elements=("Text", "Table", "Derived"), family="packing"),
    _p("certificate_of_origin", "Certificate of Origin", "modeled",
       (r"country of origin", r"certificate no", r"origin criterion", r"\bexporter\b", r"certificate of origin", r"\bcoo\b"),
       aliases=("certificate of origin", "certificate of origion", "coo", "ccvo"),
       typical_elements=("Text", "CheckboxMarks", "Presence"), family="origin"),
    _p("insurance_document", "Insurance Document", "modeled",
       (r"sum insured", r"coverage basis", r"\binsurer\b", r"policy / certificate no"),
       aliases=("insurance document", "insurance policy", "cargo insurance policy", "marine insurance"),
       typical_elements=("Text",), family="insurance"),
    _p("certificate_of_insurance", "Certificate of Insurance", "modeled", sector_id="insurance",
       markers=(r"certificate number", r"coverage status", r"\binsured\b", r"claims require notice"),
       aliases=("certificate of insurance",), typical_elements=("Text", "FreeText", "Presence", "Handwriting"),
       family="insurance"),

    # ---- Recognized for routing/review only (no extraction pack yet) ----
    _p("documentary_credit", "Documentary Credit (LC)", "recognized",
       (r"documentary credit", r"\bapplicant\b", r"expiry date", r"credit amount", r"\bmt\s?700\b", r"irrevocable"),
       aliases=("mt700", "mt 700", "lc mt700", "letter of credit"), family="credit"),
    _p("lc_application", "Letter of Credit Application", "recognized",
       (r"letter of credit application", r"documentary credit.{0,40}application", r"\blc application\b"),
       aliases=("lc application", "letter of credit application", "documentary credit application"),
       family="credit"),
    _p("lc_amendment", "LC Amendment (MT707)", "recognized",
       (r"\bmt\s?707\b", r"amendment to documentary credit", r"\bamendment number\b"),
       aliases=("mt707", "swift mt707"), family="credit"),
    _p("swift_message", "SWIFT MT7xx Message", "recognized",
       (r"\bmt\s?70[18]\b", r"swift\b.*\bmt\s?70", r"\bmt701\b", r"\bmt708\b"),
       aliases=("mt701", "mt708", "swift mt701", "swift mt708"), family="credit"),

    _p("master_bill_of_lading", "Master Bill of Lading", "recognized",
       (r"master bill of lading", r"\bocean bill of lading\b"),
       aliases=("master bill of lading",), typical_elements=("Text", "Table"), family="transport"),
    _p("air_waybill", "Air Waybill", "recognized",
       (r"air\s?way\s?bill", r"\bawb\b", r"airport of departure"),
       aliases=("air waybill", "airway bill", "air way bill", "awb"),
       typical_elements=("Text", "Table"), family="transport"),
    _p("master_air_waybill", "Master Air Waybill", "recognized",
       (r"master air\s?way\s?bill", r"\bmawb\b"),
       aliases=("master air waybill", "master airway bill", "master air way bill"), family="transport"),
    _p("house_air_waybill", "House Air Waybill", "recognized",
       (r"house air\s?way\s?bill", r"\bhawb\b"),
       aliases=("house air waybill", "house air way bill"), family="transport"),
    _p("charter_party", "Charter Party", "recognized",
       (r"charter party", r"\bcharterer\b", r"\bshipowner\b"),
       aliases=("charter party",), family="transport"),
    _p("cmr_waybill", "CMR / CIM Transport Document", "recognized",
       (r"\bcmr\b", r"cim waybill", r"consignment note"),
       aliases=("cmr", "cim waybill", "transport document cmr"), family="transport"),
    _p("forwarders_certificate_of_receipt", "Forwarder's Certificate of Receipt (FCR)", "recognized",
       (r"certificate of receipt", r"\bfcr\b", r"forwarder"),
       aliases=("fcr", "forwarders certificate of receipt"), family="transport"),
    _p("delivery_order", "Delivery Order", "recognized",
       (r"delivery order", r"please deliver"), aliases=("delivery order",), family="transport"),
    _p("delivery_note", "Delivery Note", "recognized",
       (r"delivery note", r"bon de livraison", r"this delivery note"),
       aliases=("delivery note", "bon de livraison"), family="transport"),
    _p("courier_receipt", "Courier Receipt", "recognized",
       (r"courier receipt", r"tracking number"), aliases=("courier receipt",), family="transport"),

    _p("proforma_invoice", "Proforma Invoice", "recognized",
       (r"proforma", r"provisional invoice"), aliases=("proforma invoice", "proformaprovisional invoice"),
       typical_elements=("Text", "Table"), family="commercial"),
    _p("credit_note", "Credit Note", "recognized",
       (r"credit note", r"\brefund\b"), aliases=("credit note",), family="commercial"),
    _p("debit_note", "Debit Note", "recognized",
       (r"debit note", r"amount due"), aliases=("debit note",), family="commercial"),
    _p("bill_of_exchange", "Bill of Exchange / Draft", "recognized",
       (r"bill of exchange", r"\bdrawee\b", r"\bat sight pay\b"),
       aliases=("bill of exchange", "draft"), family="commercial"),

    _p("weight_list", "Weight List", "recognized",
       (r"weight list", r"net weight", r"\btare weight\b"),
       aliases=("weight list", "packing & weight list"), typical_elements=("Text", "Table"), family="packing"),

    _p("certificate_of_analysis", "Certificate of Analysis", "recognized",
       (r"certificate of analysis", r"analytical", r"\blot no\b", r"\bassay\b"),
       aliases=("certificate of analysis", "certificate of analysis - assay"),
       typical_elements=("Text", "Table"), family="quality"),
    _p("inspection_certificate", "Inspection Certificate", "recognized",
       (r"inspection certificate", r"\binspection\b", r"certificate of inspection"),
       aliases=("inspection certificate", "certificate of inspection"),
       typical_elements=("Text", "Table", "Presence"), family="quality"),
    _p("test_certificate", "Test Certificate", "recognized",
       (r"test certificate", r"test report", r"mill test certificate"),
       aliases=("test certificate", "mill test certificate", "mill certificate"),
       typical_elements=("Text", "Table"), family="quality"),
    _p("certificate_of_quality", "Certificate of Quality", "recognized",
       (r"certificate of quality", r"quality certificate"), aliases=("certificate of quality",), family="quality"),
    _p("certificate_of_quantity", "Certificate of Quantity", "recognized",
       (r"certificate of quantity", r"quantity certificate"), aliases=("certificate of quantity",), family="quality"),
    _p("certificate_of_weight", "Certificate of Weight & Quality", "recognized",
       (r"certificate of weight", r"weight and quality", r"weight and assay", r"weight certificate"),
       aliases=("certificate of weight and quality", "certificate of weight and quantity", "weight certificate"),
       family="quality"),
    _p("sgs_certificate", "SGS Certificate", "recognized",
       (r"\bsgs\b", r"societe generale de surveillance"), aliases=("sgs certificate",), family="quality"),
    _p("certificate_of_readiness", "Certificate of Readiness for Shipment", "recognized",
       (r"certificate of readiness", r"readiness for shipment"), aliases=("certificate of readiness for shipment",),
       family="quality"),

    _p("phytosanitary_certificate", "Phytosanitary Certificate", "recognized",
       (r"phytosanitary", r"plant protection"), aliases=("phytosanitary certificate",), family="health"),
    _p("veterinary_certificate", "Veterinary Certificate", "recognized",
       (r"veterinary certificate", r"\bveterinary\b"), aliases=("veterinary certificate",), family="health"),
    _p("fumigation_certificate", "Fumigation Certificate", "recognized",
       (r"fumigation certificate", r"\bfumigation\b"), aliases=("fumigation certificate",), family="health"),
    _p("cites_certificate", "CITES Certificate", "recognized",
       (r"\bcites\b", r"endangered species"), aliases=("cites certificate",), family="health"),
    _p("ippc_certificate", "IPPC Certificate", "recognized",
       (r"\bippc\b", r"international plant protection"), aliases=("ippc certificate",), family="health"),
    _p("non_wood_certificate", "Non-Wood Packing Certificate", "recognized",
       (r"non\s?wood", r"no wood packing"), aliases=("non wood certificate",), family="health"),

    _p("eur1_movement_certificate", "EUR.1 Movement Certificate", "recognized",
       (r"eur\.?1", r"movement certificate"), aliases=("eur-1", "eur1", "eur.1"), family="origin"),
    _p("atr_movement_certificate", "A.TR Movement Certificate", "recognized",
       (r"a\.?tr\b", r"atr movement"), aliases=("atr movement certificate",), family="origin"),

    _p("bank_guarantee", "Bank Guarantee", "recognized",
       (r"bank guarantee", r"\bguarantor\b"), aliases=("bank guarantee", "guarantees bank guarantee"),
       family="guarantee"),
    _p("performance_guarantee", "Performance Guarantee", "recognized",
       (r"performance guarantee", r"performance bond"), aliases=("performance guarantee",), family="guarantee"),
    _p("advance_payment_guarantee", "Advance Payment Guarantee", "recognized",
       (r"advance payment guarantee", r"advance payment bond"), aliases=("advance payment guarantee",),
       family="guarantee"),
    _p("payment_guarantee", "Payment Guarantee", "recognized",
       (r"payment guarantee", r"\bpayment bond\b"), aliases=("payment guarantee",), family="guarantee"),
    _p("retention_guarantee", "Retention Guarantee", "recognized",
       (r"retention guarantee", r"retention money"), aliases=("retention guarantee",), family="guarantee"),
    _p("shipping_guarantee", "Shipping Guarantee", "recognized",
       (r"shipping guarantee",), aliases=("shipping guarantee",), family="guarantee"),
    _p("bid_tender_guarantee", "Bid / Tender Guarantee", "recognized",
       (r"tender bond", r"bid bond", r"tender no"),
       aliases=("bid bond", "tender bond", "bid tender guarantee"), family="guarantee"),
    _p("letter_of_indemnity", "Letter of Indemnity", "recognized",
       (r"letter of indemnity", r"\bindemnify\b"), aliases=("letter of indemnity",), family="guarantee"),

    _p("export_cargo_declaration", "Export Cargo / Goods Declaration", "recognized",
       (r"export cargo declaration", r"export goods declaration", r"customs release export"),
       aliases=("export cargo declaration", "export goods declaration", "customs release export"), family="customs"),
    _p("import_cargo_declaration", "Import Cargo / Goods Declaration", "recognized",
       (r"import cargo declaration", r"import goods declaration", r"customs release import"),
       aliases=("import cargo declaration", "import goods declaration", "custom release import"), family="customs"),
    _p("transit_declaration", "Transit Declaration", "recognized",
       (r"transit declaration",), aliases=("transit declaration",), family="customs"),
    _p("dangerous_goods_declaration", "Dangerous Goods Declaration", "recognized",
       (r"dangerous goods declaration", r"dangerous goods"), aliases=("dangerous goods declaration",), family="customs"),
    _p("transfer_manifest", "Transfer Manifest", "recognized",
       (r"transfer manifest",), aliases=("transfer manifest",), family="customs"),
    _p("flight_manifest", "Flight Manifest", "recognized",
       (r"flight manifest", r"cargo manifest"), aliases=("flight manifest",), family="customs"),
    _p("freight_booking_list", "Freight Booking List", "recognized",
       (r"freight book", r"freight booking"), aliases=("freight book list",), family="customs"),
    _p("routing_slip", "Routing Slip", "recognized",
       (r"routing slip",), aliases=("routing slip",), family="customs"),

    _p("shipment_advice", "Shipment Advice", "recognized",
       (r"shipment advice", r"advice of shipment"), aliases=("shipment advice",), family="shipment"),
    _p("shipping_agent_certificate", "Shipping Agent Certificate", "recognized",
       (r"shipping agent certificate", r"certificate from the shipping company"),
       aliases=("shipping agent certificate", "certificate from the shipping company"), family="shipment"),
    _p("beneficiary_certificate", "Beneficiary Certificate", "recognized",
       (r"beneficiary certificate", r"beneficiary's certificate"), aliases=("beneficiary certificate",),
       family="shipment"),
    _p("draft_survey_report", "Draft Survey Report", "recognized",
       (r"draft survey", r"survey report"), aliases=("draft survey report",), family="shipment"),
    _p("time_sheet", "Time Sheet / Statement of Facts", "recognized",
       (r"time sheet", r"statement of facts", r"laytime"), aliases=("time sheet",), family="shipment"),
    _p("cover_letter", "Cover Letter / Presentation Letter", "recognized",
       (r"cover letter", r"presentation letter", r"covering schedule"),
       aliases=("cover letter", "covering letter"), family="shipment"),
    _p("acceptance_certificate", "Acceptance Certificate", "recognized",
       (r"acceptance certificate", r"preliminary acceptance certificate"),
       aliases=("acceptance certificate", "preliminary acceptance certificate"), family="shipment"),
    _p("list_of_production_date", "List of Production Date", "recognized",
       (r"list of production date", r"date of production"), aliases=("list of production date",), family="shipment"),
    _p("tender_document", "Tender Document", "recognized",
       (r"invitation to bid", r"invitation to tender", r"tender invitation"),
       aliases=("tender", "invitation to bid"), family="shipment"),
    _p("terms_and_conditions", "Terms and Conditions", "recognized",
       (r"terms and conditions", r"terms & conditions"),
       aliases=("terms and conditions", "terms & conditions"), family="commercial"),
    # Transmittal copies: title phrases only. Header lines (from:/to:/subject:/sent:,
    # bare "fax" / "fax no") appear on letters and guarantees and would steal those types.
    _p("email_copy", "Email Copy", "recognized",
       (r"\bemail copy\b", r"\be-mail copy\b"),
       aliases=("email copy", "e-mail copy"), family="transmittal"),
    _p("fax_copy", "Fax Copy", "recognized",
       (r"\bfax copy\b", r"\bfax transmission\b"),
       aliases=("fax copy", "fax transmission"), family="transmittal"),
    # Catch-all pin for Journey D (unknown/unextractable uploads). No markers, so it never wins classify.
    _p("unclassified", "Unclassified (review)", "recognized",
       (), aliases=("unknown", "unclassified"), family="review"),
)

_BY_ID: dict[str, DocumentTypeProfile] = {p.type_id: p for p in _PROFILES}


def all_document_types() -> tuple[DocumentTypeProfile, ...]:
    return _PROFILES


def profile(type_id: str) -> DocumentTypeProfile | None:
    return _BY_ID.get(type_id)


def classification_markers() -> dict[str, tuple[str, ...]]:
    """Marker map for every type that carries at least one classifier marker."""
    return {p.type_id: p.markers for p in _PROFILES if p.markers}


def modeled_document_types() -> frozenset[str]:
    return frozenset(p.type_id for p in _PROFILES if p.status == "modeled")


def recognized_only_document_types() -> frozenset[str]:
    return frozenset(p.type_id for p in _PROFILES if p.status == "recognized")

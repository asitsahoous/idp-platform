# Milestone M2: Reusable Element Harness, Declarative Contracts & Three-Layer Attribution

> **In plain language:** M2 replaces one-off logic with reusable building blocks. There are 8 general skills, such as reading tables, key-value pairs, checkboxes, and handwriting. Each document type adds only its own specific rules. When something goes wrong, this structure shows whether the fault lies in a general skill, a document-specific setting, or a business rule.

This is the **single M2 specification**. Former increment notes (`m2-table-derived-executors.md`, `m2-checkbox-presence-executors.md`, `m2-free-text-handwriting-executors.md`) are merged into [section 6](#6-dedicated-element-executors-code).

Milestone M2 decouples document understanding mechanics from document type business rules. It introduces the **Element Harness Registry**, the **8 Platform Element Skills**, **Type-by-Element Cells**, and the **Parser Gateway boundary**. In the continuous learning loop, M2 creates the architectural foundation for **Three-Layer Attribution**, ensuring that when a field extraction is corrected, triage targets the exact layer responsible rather than polluting generic mechanics with business semantics.

---

## 1. Overview & Scope

### In-Scope
- **8 Platform Element Skills:** Reusable capability packages (`Table`, `KeyValue`, `CheckboxMarks`, `FreeText`, `Presence`, `Handwriting`, `Text`, `Derived`).
- **Three-Layer Contract Hierarchy:** Strict separation between generic element mechanics (Layer 1), type-by-element cells (Layer 2), and document-type contracts (Layer 3).
- **Three-Layer Attribution:** Accurate attribution of extraction failures to generic OCR/table mechanics vs. document-type column mappings vs. domain validation rules.
- **Parser Gateway Boundary (`ParserGateway`):** Strong abstraction layer decoupling raw layout/OCR engines (Docling, PDFium, OCR) from downstream extraction.
- **Cryptographic Context Pinning:** Recording SHA-256 digests of the platform element skill, cell, and document type contract in the execution context.
- **Dedicated Element Executors:** Deterministic Python executors for table parsing, derived arithmetic, regex markers, and presence verification.

### Out-of-Scope (Boundaries)
- M2 does **not** allow platform element skills to store customer document values, tenant identifiers, or domain semantics.
- M2 does **not** permit runtime execution to mutate any pinned skill or cell.
- M2 does **not** perform classification or multi-page packet segmentation (deferred to M3).

---

## 2. Concept & Three-Layer Architecture

```mermaid
flowchart TD
    subgraph Layer1[Layer 1: Platform Element Skill]
        ES[Generic Element Mechanics]
        ES -->|Table, KeyValue, Text, etc.| PinnedES[Pinned element_skill_sha256]
    end

    subgraph Layer2[Layer 2: Type x Element Cell]
        Cell[Scoped Type Guidance]
        Cell -->|Column maps, regex markers, formulas| PinnedCell[Pinned cell_sha256]
    end

    subgraph Layer3[Layer 3: Document Type Contract]
        TypeContract[Business Rules & Schema]
        TypeContract -->|Field meaning, validation, consequences| PinnedType[Pinned type_contract_sha256]
    end

    ParserGateway[Parser Gateway Boundary] --> ExtractionEngine[Extraction Engine / Graph Node]
    PinnedES --> ExtractionEngine
    PinnedCell --> ExtractionEngine
    PinnedType --> ExtractionEngine
    
    ExtractionEngine --> Result[Execution Result with Pinned Hashes]
```

### The Three Layers Explained

| Layer | Component | Ownership & Responsibilities | Forbidden Content |
|---|---|---|---|
| **Layer 1** | **Platform Element Skill** | Generic perception and layout mechanics (e.g., table grid alignment, OCR line merging, checkbox detection). | Specific field names, tenant data, domain business rules. |
| **Layer 2** | **Type-by-Element Cell** | Scoped mapping for one element in one document type (e.g., column names for Bill of Lading container table). | Generic OCR algorithms, cross-document business logic. |
| **Layer 3** | **Document Type Contract** | Field semantics, requiredness, normalization formulas, cross-field integrity checks, downstream consequence. | OCR engine configuration or low-level bounding box math. |

### Failure Attribution in the Continuous Learning Loop

When an extraction correction arrives via M1 evidence capture, triage attributes the root cause to exactly one layer:

```
                          Extraction Failure Occurred
                                      │
              ┌───────────────────────┼───────────────────────┐
              ▼                       ▼                       ▼
    [Platform Element Layer]    [Type-Element Cell Layer]   [Document Type Layer]
    • Split cell in table       • Column header renamed     • Required field missing
    • OCR character mistake     • Regex marker offset       • Total sum mismatch
    • Checkbox false negative   • Date format ambiguity     • Invalid port code
              │                       │                       │
              ▼                       ▼                       ▼
    Propose Element Candidate   Propose Cell Candidate     Propose Schema/Rule Candidate
```

---

## 3. Milestone Gates & Verification Criteria

| Gate Name | Trigger Point | Verification Condition | Action on Failure | Exit Status |
|---|---|---|---|---|
| **Registry Digest Gate** | Worker Execution Start | Verify that runtime SHA-256 digests for Element Skill, Cell, and Type Contract match context pins. | Reject execution; transition package to `FAILED`. | `INVALID_PIN` |
| **Layer Isolation Gate** | Static Analysis / Review | Verify that platform element `SKILL.md` and `errors.md` contain zero tenant names or domain-specific field keys. | Reject skill release or candidate generation. | `POLLUTED_SKILL` |
| **Parser Gateway Schema Gate** | Document Parse | Ensure parser output strictly matches the canonical `ParserArtifact` structure (blocks, tokens, bounding boxes, text). | Fail parse node; record parser error in attempt ledger. | `PARSER_ERROR` |
| **Cell Schema Conformance Gate** | Cell Registration | Ensure type-cell JSON conforms to the schema required by the corresponding element manifest. | Reject cell registration on startup. | `INVALID_CELL_CONTRACT` |
| **Derived Arithmetic Gate** | Derived Executor Execution | Compute derived fields from declared inputs; confirm scaling and mathematical precision without division by zero. | Fail derived field calculation; mark field as `EXCEPTION`. | `ARITHMETIC_ERROR` |

---

## 4. Skill Files & Directory Layout

### Platform Element Skills (`src/idp_platform/elements/`)
```
src/idp_platform/elements/
├── checkbox_marks/v1/
│   ├── CHANGELOG.md
│   ├── SKILL.md
│   ├── element_manifest.json
│   └── errors.md
├── derived/v1/
│   ├── CHANGELOG.md
│   ├── SKILL.md
│   ├── element_manifest.json
│   └── errors.md
├── free_text/v1/
├── handwriting/v1/
├── key_value/v1/
├── presence/v1/
├── table/v1/
│   ├── CHANGELOG.md
│   ├── SKILL.md
│   ├── element_manifest.json
│   └── errors.md
└── text/v1/
```

### Type-by-Element Cells (`src/idp_platform/domains/trade_finance/bill_of_lading/v1/cells/`)
```
src/idp_platform/domains/trade_finance/bill_of_lading/v1/
├── element_contract.json               # Maps document fields to element kinds
└── cells/
    ├── derived.json                    # Derived calculation formulas
    ├── presence.json                   # Signature/stamp presence markers
    ├── table.json                      # Table column definitions & headers
    └── text.json                       # Text regex extraction anchors
```

### Sample: `table/v1/element_manifest.json`
```json
{
  "version": "v1",
  "element_kind": "Table",
  "allowed_model_profiles": ["fixture-v1", "local-ollama-vision-v1"],
  "output_contract": {
    "value": "structured-grid-or-null",
    "structure_confidence": "required",
    "evidence": "cell-and-table-regions"
  }
}
```

### Sample: `cells/table.json` (Bill of Lading Container Table Cell)
```json
{
  "version": "v1",
  "document_type": "bill_of_lading",
  "element_kind": "Table",
  "table_target": "container_and_goods_table",
  "columns": [
    {
      "column_id": "container_number",
      "header_aliases": ["Container No.", "CNTR NO", "Container #"],
      "data_type": "string",
      "required": true
    },
    {
      "column_id": "seal_number",
      "header_aliases": ["Seal No.", "SEAL NO"],
      "data_type": "string",
      "required": false
    },
    {
      "column_id": "package_count",
      "header_aliases": ["No. of Pkgs", "Packages", "Qty"],
      "data_type": "integer",
      "required": true
    },
    {
      "column_id": "gross_weight_kg",
      "header_aliases": ["Gross Weight", "Gross Wt (kg)", "Weight"],
      "data_type": "number",
      "required": true
    }
  ]
}
```

---

## 5. Execution Context Pinned Schema

When M2 executes a package run, `package_runs.execution_context` records the exact SHA-256 hashes:

```json
{
  "runtime_pins": {
    "document_type": {
      "type_id": "bill_of_lading",
      "version": "v1",
      "contract_sha256": "4b6e828d1c9..."
    },
    "element_skills": {
      "Table": {
        "version": "v1",
        "manifest_sha256": "c8e47b01d3..."
      },
      "Text": {
        "version": "v1",
        "manifest_sha256": "9a38f71c4e..."
      },
      "Derived": {
        "version": "v1",
        "manifest_sha256": "1f82b930d6..."
      }
    },
    "type_element_cells": {
      "container_table": {
        "cell_id": "cells/table.json",
        "cell_sha256": "88ef920a1c..."
      },
      "derived_total_weight": {
        "cell_id": "cells/derived.json",
        "cell_sha256": "55ba120c9e..."
      }
    }
  }
}
```

---

## 6. Dedicated element executors (code)

These executors live in `src/idp_platform/elements/executors.py`. Platform skills own mechanics; type-by-element cells own mapping; the type pack owns business rules. Corrections cannot edit an active executor; they become M4/M5 candidates only.

### Table and Derived

The table executor accepts a type cell's explicit column mapping. It preserves cell-level evidence, ignores headers, recognizes configured total labels, and continues data rows across multiple table elements and pages. Total rows are returned as separate cross-check evidence and never become data rows.

The derived executor performs deterministic decimal summation only. It needs a declared source key, a bounded scale, at least one row, and the source-column evidence. It cannot use a model or a displayed footer value as a substitute for the declared input rows.

**Bill of Lading proving path:** the table cell declares the six goods columns and `TOTAL` as a cross-check label. Its derived cell declares that `gross_weight_kg` is the two-decimal sum of the goods-line weight column. The domain harness still enforces that the displayed footer must equal that sum, and retains its bounded retry trace.

### Checkbox and Presence

Checkbox/mark handling returns `checked`, `unchecked`, `ambiguous`, or `obscured`, with the mark region and optional parser confidence. The executor never turns ambiguity into a guessed answer.

Presence handling is separate. It determines only whether an expected marked, signature, stamp, or text region is visibly present, absent, or ambiguous. A present signature or stamp is not a claim of authenticity, authority, or legal validity.

The Bill of Lading presence cell declares the expected signature region, allowed canonical element kind, and its illegibility token. The generic presence executor supplies the evidence-backed presence result; the type harness retains the trade-specific legibility and endorsement rule.

### Free text and handwriting

The `FreeText` executor returns only the ordered `text_block` regions declared by a pinned type-by-element cell. It does not expand a search region, reorder spans, summarize, or infer a business conclusion.

The `Handwriting` executor consumes only canonical `handwriting_region` lines. Each line retains its parser candidate, confidence, page, and crop box. A line below the cell-pinned threshold is an explicit abstention; it is never repaired, substituted, or promoted to a document decision.

The Certificate of Insurance fixture is the second runnable domain proof (two-span coverage narrative plus one handwritten underwriter note). This remains fixture-only: the saved parse JSON is the parser boundary.

---

## 7. Verification & Implementation References

- **Registry Implementation:** `src/idp_platform/elements/registry.py`
- **Element Executors:** `src/idp_platform/elements/executors.py`
- **Parser Gateway:** `src/idp_platform/parsers/gateway.py`
- **Attribution / executor tests:** `tests/test_m2_element_harness.py`, `tests/test_table_derived_executors.py`, `tests/test_free_text_handwriting_executors.py`
- **Acceptance Verification Command:**
  ```bash
  uv run python -m unittest tests.test_m2_element_harness tests.test_table_derived_executors tests.test_free_text_handwriting_executors
  uv run python scripts/verify_build_complete.py --full
  ```

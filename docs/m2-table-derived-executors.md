# Table and Derived Executors

> Canonical M2 overview: [m2-element-harness-attribution.md](m2-element-harness-attribution.md). This file is the executor increment.

This module provides the first reusable runtime mechanics behind the Table
and Derived element skills. It proves the separation required by the harness:
the platform owns table structure and arithmetic mechanics; a type-by-element
cell owns column meaning and formula inputs; the type harness owns document
rules and exception policy.

## Table execution

The table executor accepts a type cell's explicit column mapping. It preserves
cell-level evidence, ignores headers, recognizes configured total labels, and
continues data rows across multiple table elements and pages. Total rows are
returned as separate cross-check evidence and never become data rows.

## Derived execution

The derived executor performs deterministic decimal summation only. It needs a
declared source key, a bounded scale, at least one row, and the source-column
evidence. It cannot use a model or a displayed footer value as a substitute
for the declared input rows.

## Bill of Lading proving path

The Bill of Lading table cell declares the six goods columns and `TOTAL` as a
cross-check label. Its derived cell declares that `gross_weight_kg` is the
two-decimal sum of the goods-line weight column. The domain harness still
enforces the trade-specific rule that the displayed footer must equal that
sum, and retains its bounded retry trace.

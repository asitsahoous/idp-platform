"""Stable contracts for executable, sector-specific domain adapters."""

from __future__ import annotations

from typing import Any, Literal, NotRequired, Protocol, TypedDict


ElementKind = Literal[
    "Table",
    "KeyValue",
    "CheckboxMarks",
    "FreeText",
    "Presence",
    "Handwriting",
    "Text",
    "Derived",
]


class ElementFieldContract(TypedDict):
    """Declarative element behavior for one schema field."""

    field_id: str
    kind: ElementKind
    evidence_required: bool
    retry_eligible: bool
    source_element_id: NotRequired[str]
    source_element_ids: NotRequired[list[str]]
    regex: NotRequired[str]
    boolean_mapping: NotRequired[dict[str, bool]]


class ElementContract(TypedDict):
    """Complete element declarations pinned with a domain snapshot."""

    contract_version: str
    fields: list[ElementFieldContract]


class RetryPolicy(TypedDict):
    """Total field-attempt limits, including the initial extraction attempt."""

    policy_version: str
    default_max_attempts: int
    field_max_attempts: dict[str, int]


class DocumentAllocation(TypedDict):
    """Document-level complexity routing allocation initialized by the type harness."""

    document_id: str
    starting_tier: int
    max_document_budget_units: int
    remaining_cost_units: int


class DomainHarness(Protocol):
    """Deterministic domain behavior supplied to the sector-neutral graph."""

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]: ...
    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]: ...
    def verify(self, parse_artifact: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]: ...
    def retry(self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str) -> dict[str, Any]: ...
    def retry_attempt(self, extraction: dict[str, Any], field_id: str) -> dict[str, Any]: ...
    def apply_rules(self, extraction: dict[str, Any], attempts: list[dict[str, Any]]) -> list[dict[str, Any]]: ...

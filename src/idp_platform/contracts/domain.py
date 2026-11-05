"""Stable contracts for executable, sector-specific domain adapters."""

from __future__ import annotations

from typing import Any, Protocol, TypedDict


class RetryPolicy(TypedDict):
    """Total field-attempt limits, including the initial extraction attempt."""

    policy_version: str
    default_max_attempts: int
    field_max_attempts: dict[str, int]


class DomainHarness(Protocol):
    """Deterministic domain behavior supplied to the sector-neutral graph."""

    def extract(self, parse_artifact: dict[str, Any]) -> dict[str, Any]: ...
    def initial_attempts(self, parse_artifact: dict[str, Any]) -> list[dict[str, Any]]: ...
    def verify(self, parse_artifact: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]: ...
    def retry(self, parse_artifact: dict[str, Any], extraction: dict[str, Any], field_id: str) -> dict[str, Any]: ...
    def retry_attempt(self, extraction: dict[str, Any], field_id: str) -> dict[str, Any]: ...
    def apply_rules(self, extraction: dict[str, Any], attempts: list[dict[str, Any]]) -> list[dict[str, Any]]: ...

"""Resolve pinned rule catalogs from domains/rule_catalogs."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")
_VERSION = re.compile(r"^[0-9]+$")


class UnknownRuleCatalog(KeyError):
    """No catalog registered for the requested rulebook."""


_RULES_ROOT = Path(__file__).resolve().parent.parent / "domains" / "rule_catalogs"


def _validate_catalog(catalog: dict[str, Any], *, sector_id: str, rulebook_id: str, version: str) -> None:
    required = {"rulebook_id", "sector_id", "version", "display_name", "rules"}
    if not isinstance(catalog, dict) or not required.issubset(catalog):
        raise ValueError("Rule catalog has an unsupported shape")
    if catalog["rulebook_id"] != rulebook_id or catalog["sector_id"] != sector_id or catalog["version"] != version:
        raise ValueError("Rule catalog identity does not match its path")
    rules = catalog["rules"]
    if not isinstance(rules, list) or not rules:
        raise ValueError("Rule catalog must declare at least one rule")
    seen: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Each rule must be an object")
        rule_id = rule.get("rule_id")
        if not isinstance(rule_id, str) or not _IDENTIFIER.fullmatch(rule_id) or rule_id in seen:
            raise ValueError("Rule catalog rule_id values must be unique valid identifiers")
        if rule.get("version") != version:
            raise ValueError(f"Rule {rule_id} version must match catalog version")
        if "check" not in rule or "fail" not in rule:
            raise ValueError(f"Rule {rule_id} must declare check and fail")
        seen.add(rule_id)


def resolve_rule_catalog(
    sector_id: str, rulebook_id: str, version: str = "1",
) -> tuple[dict[str, Any], str]:
    """Load catalog.json and return (catalog, sha256 digest of raw bytes)."""
    for value in (sector_id, rulebook_id):
        if not _IDENTIFIER.fullmatch(value):
            raise ValueError("Rule catalog identifiers may contain lowercase letters, digits, and _")
    if not _VERSION.fullmatch(version):
        raise ValueError("Rule catalog version must be a numeric string")
    root = _RULES_ROOT.resolve()
    path = (root / sector_id / rulebook_id / "catalog.json").resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise UnknownRuleCatalog(f"Unknown rule catalog: {sector_id}/{rulebook_id}")
    raw = path.read_bytes()
    try:
        catalog = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Rule catalog must be valid JSON") from exc
    _validate_catalog(catalog, sector_id=sector_id, rulebook_id=rulebook_id, version=version)
    return catalog, hashlib.sha256(raw).hexdigest()


def rule_by_id(catalog: dict[str, Any], rule_id: str) -> dict[str, Any]:
    for rule in catalog["rules"]:
        if rule["rule_id"] == rule_id:
            return rule
    raise KeyError(rule_id)


def list_rule_catalogs() -> list[dict[str, str]]:
    """Enumerate rulebooks available on disk for Studio / API discovery."""
    if not _RULES_ROOT.is_dir():
        return []
    entries: list[dict[str, str]] = []
    for sector in sorted(p for p in _RULES_ROOT.iterdir() if p.is_dir()):
        for rulebook in sorted(p for p in sector.iterdir() if p.is_dir()):
            catalog_path = rulebook / "catalog.json"
            if not catalog_path.is_file():
                continue
            try:
                catalog, digest = resolve_rule_catalog(sector.name, rulebook.name, "1")
            except (ValueError, UnknownRuleCatalog):
                continue
            executable = sum(1 for r in catalog["rules"] if r.get("executable", True) is not False)
            entries.append({
                "sector_id": sector.name,
                "rulebook_id": rulebook.name,
                "version": catalog["version"],
                "display_name": catalog["display_name"],
                "digest": digest,
                "rule_count": str(len(catalog["rules"])),
                "executable_rule_count": str(executable),
            })
    return entries


def validate_manifest_rules(
    sector_id: str,
    rulebook_id: str,
    comparison_rules: list[dict[str, object]],
    *,
    version: str = "1",
) -> None:
    """Ensure every enabled packet rule exists, is executable, and versions match."""
    catalog, _ = resolve_rule_catalog(sector_id, rulebook_id, version)
    for entry in comparison_rules:
        if not isinstance(entry, dict):
            raise ValueError("Packet comparison rules have an unsupported shape")
        rule_id = entry.get("rule_id")
        rule_version = entry.get("version")
        if not isinstance(rule_id, str):
            raise ValueError("Packet comparison rule_id must be a string")
        rule = rule_by_id(catalog, rule_id)
        if str(rule_version) != rule["version"]:
            raise ValueError(f"Packet rule {rule_id} version does not match catalog")
        if rule.get("executable") is False:
            raise ValueError(f"Packet rule {rule_id} is not executable: {rule.get('deferred_reason', 'deferred')}")

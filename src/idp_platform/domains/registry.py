"""Resolve immutable domain-pack snapshots from the local repository."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from idp_platform.contracts.base import TypeSnapshotRef
from idp_platform.contracts.domain import ElementContract, ElementFieldContract, RetryPolicy

_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")


class UnknownTypeSnapshot(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class DomainBinding:
    sector_id: str
    document_type_id: str
    version: str
    harness_id: str
    rules_version: str
    model_registry_version: str
    prompt_builder_version: str
    fixture_filename: str
    expected_filename: str
    retry_policy_filename: str
    element_contract_filename: str

    @property
    def element_contract(self) -> ElementContract:
        """Resolve and validate this binding's complete element declaration."""
        return resolve_element_contract(self)


_BINDINGS: dict[tuple[str, str, str], DomainBinding] = {
    ("trade_finance", "bill_of_lading", "v1"): DomainBinding(
        "trade_finance", "bill_of_lading", "v1", "trade_finance.bill_of_lading.v1",
        "bill-of-lading-rules-v1", "fixture-v1", "fixture-harness-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("insurance", "certificate_of_insurance", "v1"): DomainBinding(
        "insurance", "certificate_of_insurance", "v1", "declarative.fixture.v1",
        "certificate-of-insurance-rules-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
}


def resolve_type_snapshot(
    sector_id: str,
    document_type_id: str,
    version: str,
    domains_root: Path | None = None,
) -> TypeSnapshotRef:
    for value in (sector_id, document_type_id, version):
        if not _IDENTIFIER.fullmatch(value):
            raise ValueError("Domain pack identifiers may contain lowercase letters, digits, _ and -")
    root = domains_root or Path(__file__).parent
    snapshot = (root / sector_id / document_type_id / version).resolve()
    if not snapshot.is_relative_to(root.resolve()) or not snapshot.is_dir():
        raise UnknownTypeSnapshot(f"Unknown type snapshot: {sector_id}/{document_type_id}/{version}")

    digest = hashlib.sha256()
    # A type snapshot is declarative data. Runtime Python, bytecode, editor
    # metadata, and caches must not affect a portable contract digest.
    files = sorted(
        path
        for path in snapshot.rglob("*")
        if path.is_file()
        and path.suffix not in {".py", ".pyc"}
        and "__pycache__" not in path.parts
        and not path.name.startswith(".")
    )
    if not files:
        raise UnknownTypeSnapshot(f"Type snapshot is empty: {sector_id}/{document_type_id}/{version}")
    for path in files:
        if path.is_symlink():
            raise ValueError(f"Symlinks are not permitted in a type snapshot: {path}")
        relative = path.relative_to(snapshot).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return TypeSnapshotRef(sector_id, document_type_id, version, digest.hexdigest())


def domain_pack_path(sector_id: str, document_type_id: str, version: str) -> Path:
    """Resolve a declarative pack path using the same identifier boundary as pins."""
    resolve_type_snapshot(sector_id, document_type_id, version)
    return Path(__file__).parent / sector_id / document_type_id / version


def resolve_domain_binding(sector_id: str, document_type_id: str, version: str) -> DomainBinding:
    """Return the explicitly registered executable adapter or fail closed."""
    resolve_type_snapshot(sector_id, document_type_id, version)
    try:
        return _BINDINGS[(sector_id, document_type_id, version)]
    except KeyError as exc:
        raise UnknownTypeSnapshot(
            f"No executable domain binding: {sector_id}/{document_type_id}/{version}"
        ) from exc


def resolve_retry_policy(binding: DomainBinding) -> RetryPolicy:
    """Load the registered pack's declarative attempt limits or fail closed."""
    pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
    policy = json.loads((pack / binding.retry_policy_filename).read_text(encoding="utf-8"))
    if not isinstance(policy, dict) or set(policy) != {
        "policy_version", "default_max_attempts", "field_max_attempts"
    }:
        raise ValueError("Retry policy must declare its version, default and field attempt limits")
    if policy["policy_version"] != "1":
        raise ValueError("Unsupported retry policy version")
    overrides = policy["field_max_attempts"]
    if not isinstance(overrides, dict):
        raise ValueError("Retry policy field_max_attempts must be an object")
    limits = [policy["default_max_attempts"], *overrides.values()]
    if any(type(limit) is not int or limit < 1 for limit in limits):
        raise ValueError("Retry policy limits must be positive integers including the initial attempt")
    schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))
    unknown_fields = set(overrides) - {field["name"] for field in schema["fields"]}
    if unknown_fields:
        raise ValueError(f"Retry policy references unknown schema fields: {sorted(unknown_fields)}")
    return {
        "policy_version": policy["policy_version"],
        "default_max_attempts": policy["default_max_attempts"],
        "field_max_attempts": overrides,
    }


def resolve_element_contract(binding: DomainBinding) -> ElementContract:
    """Require exactly one well-typed element declaration per schema field."""
    pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
    contract = json.loads((pack / binding.element_contract_filename).read_text(encoding="utf-8"))
    if not isinstance(contract, dict) or set(contract) != {"contract_version", "fields"}:
        raise ValueError("Element contract must declare its version and fields")
    if contract["contract_version"] != "1":
        raise ValueError("Unsupported element contract version")
    if not isinstance(contract["fields"], list):
        raise ValueError("Element contract fields must be an array")
    schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))
    schema_fields = [field["name"] for field in schema["fields"]]
    if len(schema_fields) != len(set(schema_fields)):
        raise ValueError("Schema fields must have unique names")
    declared: set[str] = set()
    fields: list[ElementFieldContract] = []
    for field in contract["fields"]:
        required = {"field_id", "kind", "evidence_required", "retry_eligible"}
        optional = {"source_element_id", "regex", "boolean_mapping"}
        if not isinstance(field, dict) or not required <= set(field) or set(field) - required - optional:
            raise ValueError("Element declarations must contain field_id, kind and boolean flags")
        field_id = field["field_id"]
        if not isinstance(field_id, str) or field_id not in schema_fields:
            raise ValueError(f"Element contract references unknown schema field: {field_id!r}")
        if field_id in declared:
            raise ValueError(f"Element contract declares a schema field more than once: {field_id}")
        if not isinstance(field["kind"], str) or field["kind"] not in {
            "Text", "Table", "Presence", "Derived"
        }:
            raise ValueError(f"Unsupported element kind for {field_id}: {field['kind']!r}")
        if any(type(field[flag]) is not bool for flag in ("evidence_required", "retry_eligible")):
            raise ValueError(f"Element contract flags must be booleans for {field_id}")
        source = field.get("source_element_id")
        if "source_element_id" in field and (not isinstance(source, str) or not source.strip()):
            raise ValueError(f"Invalid source_element_id for {field_id}")
        if source is not None and field["kind"] not in {"Text", "Presence"}:
            raise ValueError(f"Source mapping is unsupported for {field_id}")
        if "regex" in field:
            if field["kind"] != "Text" or source is None or not isinstance(field["regex"], str):
                raise ValueError(f"Regex requires a Text source mapping for {field_id}")
            try:
                pattern = re.compile(field["regex"])
            except re.error as exc:
                raise ValueError(f"Invalid regex for {field_id}") from exc
            if pattern.groups != 1:
                raise ValueError(f"Regex must have exactly one capture group for {field_id}")
        if "boolean_mapping" in field:
            mapping = field["boolean_mapping"]
            if (field["kind"] != "Presence" or source is None or not isinstance(mapping, dict)
                    or not mapping or any(not isinstance(k, str) or not k for k in mapping)
                    or any(type(v) is not bool for v in mapping.values())
                    or set(mapping.values()) != {True, False}):
                raise ValueError(f"Invalid boolean mapping for {field_id}")
        if source is not None and field["kind"] == "Presence" and "boolean_mapping" not in field:
            raise ValueError(f"Presence source mapping requires boolean_mapping for {field_id}")
        declared.add(field_id)
        fields.append(dict(field))
    missing = set(schema_fields) - declared
    if missing:
        raise ValueError(f"Element contract is missing schema fields: {sorted(missing)}")
    return {"contract_version": contract["contract_version"], "fields": fields}

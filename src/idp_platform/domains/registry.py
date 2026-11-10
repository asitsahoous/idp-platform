"""Resolve immutable domain-pack snapshots from the local repository."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from idp_platform.contracts.base import (
    ElementCellSnapshotRef,
    ElementSkillSnapshotRef,
    TypeSnapshotRef,
)
from idp_platform.contracts.domain import ElementContract, ElementFieldContract, RetryPolicy
from idp_platform.evaluation.routing import RoutingProfile
from idp_platform.contracts.packet import PacketManifest

_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
_ELEMENT_DIRECTORIES = {
    "Table": "table",
    "KeyValue": "key_value",
    "CheckboxMarks": "checkbox_marks",
    "FreeText": "free_text",
    "Presence": "presence",
    "Handwriting": "handwriting",
    "Text": "text",
    "Derived": "derived",
}


class UnknownTypeSnapshot(LookupError):
    pass


class UnknownElementSnapshot(LookupError):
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
    routing_profile_filename: str = "routing_profile.json"
    runtime_schema: dict[str, Any] | None = None
    runtime_element_contract: ElementContract | None = None
    runtime_retry_policy: RetryPolicy | None = None
    runtime_routing_profile: dict[str, Any] | None = None
    runtime_cells: dict[str, Any] | None = field(default=None)

    @property
    def element_contract(self) -> ElementContract:
        """Resolve and validate this binding's complete element declaration."""
        if self.runtime_element_contract is not None:
            return self.runtime_element_contract
        return resolve_element_contract(self)

    @property
    def is_tenant_runtime(self) -> bool:
        return self.runtime_element_contract is not None


@dataclass(frozen=True, slots=True)
class ResolvedElementField:
    """The three pinned layers needed to process one declared field.

    The platform skill supplies only generic mechanics; the cell adds scoped
    type-by-element guidance; the type contract supplies the field meaning.
    """

    field: ElementFieldContract
    platform_skill: ElementSkillSnapshotRef
    cell: ElementCellSnapshotRef


@dataclass(frozen=True, slots=True)
class ElementCell:
    """Validated, immutable cell content used by its matching executor only."""

    snapshot: ElementCellSnapshotRef
    executor_config: dict[str, Any]


def _validate_element_executor_config(element_kind: str, config: dict[str, Any]) -> None:
    """Validate generic execution bounds before a type harness reads a cell."""
    if element_kind not in {"FreeText", "Handwriting"}:
        return
    fields = config.get("fields")
    if set(config) != {"fields"} or not isinstance(fields, dict) or not fields:
        raise ValueError(f"{element_kind} cell requires a non-empty fields object")
    required = {"element_ids", "max_spans"} if element_kind == "FreeText" else {
        "element_ids", "minimum_confidence"
    }
    for field_id, mapping in fields.items():
        if not isinstance(field_id, str) or not field_id or not isinstance(mapping, dict) or set(mapping) != required:
            raise ValueError(f"Invalid {element_kind} cell field configuration")
        element_ids = mapping["element_ids"]
        if (not isinstance(element_ids, list) or not element_ids or len(element_ids) > 64
                or any(not isinstance(item, str) or not item.strip() for item in element_ids)
                or len(set(element_ids)) != len(element_ids)):
            raise ValueError(f"Invalid {element_kind} cell element IDs")
        if element_kind == "FreeText":
            max_spans = mapping["max_spans"]
            if type(max_spans) is not int or not 1 <= max_spans <= 64 or len(element_ids) > max_spans:
                raise ValueError("Invalid FreeText cell max_spans")
        else:
            confidence = mapping["minimum_confidence"]
            if type(confidence) not in {int, float} or not 0 <= confidence <= 1:
                raise ValueError("Invalid Handwriting cell minimum_confidence")


_BINDINGS: dict[tuple[str, str, str], DomainBinding] = {
    ("trade_finance", "bill_of_lading", "v1"): DomainBinding(
        "trade_finance", "bill_of_lading", "v1", "trade_finance.bill_of_lading.v1",
        "bill-of-lading-rules-v1", "fixture-v1", "fixture-harness-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("trade_finance", "commercial_invoice", "v1"): DomainBinding(
        "trade_finance", "commercial_invoice", "v1", "declarative.fixture.v1",
        "commercial-invoice-rules-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("trade_finance", "packing_list", "v1"): DomainBinding(
        "trade_finance", "packing_list", "v1", "trade_finance.packing_list.v1",
        "packing-list-rules-v1", "fixture-v1", "packing-list-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("trade_finance", "insurance_document", "v1"): DomainBinding(
        "trade_finance", "insurance_document", "v1", "declarative.fixture.v1",
        "insurance-document-rules-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("trade_finance", "certificate_of_origin", "v1"): DomainBinding(
        "trade_finance", "certificate_of_origin", "v1", "declarative.fixture.v1",
        "certificate-of-origin-rules-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("trade_finance", "documentary_credit", "v1"): DomainBinding(
        "trade_finance", "documentary_credit", "v1", "declarative.fixture.v1",
        "documentary-credit-rules-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("insurance", "certificate_of_insurance", "v1"): DomainBinding(
        "insurance", "certificate_of_insurance", "v1", "declarative.fixture.v1",
        "certificate-of-insurance-rules-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
    ("trade_finance", "unclassified", "v1"): DomainBinding(
        "trade_finance", "unclassified", "v1", "declarative.fixture.v1",
        "unclassified-review-v1", "fixture-v1", "declarative-fixture-v1",
        "fixture_parse_artifact.json", "fixture_expected_extraction.json", "retry_policy.json",
        "element_contract.json",
    ),
}


def registered_document_types() -> frozenset[str]:
    """Document type IDs that have an executable (extraction-capable) binding in any sector."""
    return frozenset(document_type for _, document_type, _ in _BINDINGS if document_type != "unclassified")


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


def _directory_digest(directory: Path) -> str:
    """Hash a declarative snapshot while rejecting executable indirection."""
    if not directory.is_dir():
        raise UnknownElementSnapshot(f"Missing snapshot directory: {directory}")
    digest = hashlib.sha256()
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    if not files:
        raise UnknownElementSnapshot(f"Snapshot is empty: {directory}")
    for path in files:
        if path.is_symlink() or path.suffix in {".py", ".pyc"} or "__pycache__" in path.parts:
            raise ValueError(f"Element snapshots may contain declarative files only: {path}")
        relative = path.relative_to(directory).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _element_directory(element_kind: str) -> str:
    try:
        return _ELEMENT_DIRECTORIES[element_kind]
    except KeyError as exc:
        raise UnknownElementSnapshot(f"Unsupported element kind: {element_kind!r}") from exc


def resolve_element_skill_snapshot(
    element_kind: str,
    version: str = "v1",
    elements_root: Path | None = None,
) -> ElementSkillSnapshotRef:
    """Resolve a platform-owned, immutable element capability snapshot.

    A snapshot requires instructional, error-memory, and machine-readable
    contract artifacts.  It deliberately has no document-type fields.
    """
    if not _IDENTIFIER.fullmatch(version):
        raise ValueError("Element skill version must be a valid identifier")
    directory_name = _element_directory(element_kind)
    root = elements_root or Path(__file__).parents[1] / "elements"
    snapshot = (root / directory_name / version).resolve()
    if not snapshot.is_relative_to(root.resolve()):
        raise UnknownElementSnapshot("Element snapshot escapes its registry root")
    manifest_path = snapshot / "element_manifest.json"
    required_files = ("SKILL.md", "errors.md", "CHANGELOG.md", "element_manifest.json")
    if any(not (snapshot / name).is_file() for name in required_files):
        raise UnknownElementSnapshot(f"Incomplete element snapshot: {element_kind}/{version}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Element manifest must be valid JSON: {element_kind}/{version}") from exc
    if not isinstance(manifest, dict) or set(manifest) != {
        "element_kind", "version", "allowed_model_profiles", "output_contract"
    }:
        raise ValueError(f"Unsupported element manifest shape: {element_kind}/{version}")
    if manifest["element_kind"] != element_kind or manifest["version"] != version:
        raise ValueError(f"Element manifest identity does not match its registry path: {element_kind}/{version}")
    if (
        not isinstance(manifest["allowed_model_profiles"], list)
        or not manifest["allowed_model_profiles"]
        or any(not isinstance(profile, str) or not profile for profile in manifest["allowed_model_profiles"])
        or not isinstance(manifest["output_contract"], dict)
    ):
        raise ValueError(f"Invalid model profiles or output contract: {element_kind}/{version}")
    return ElementSkillSnapshotRef(element_kind, version, _directory_digest(snapshot))


def resolve_element_allowed_profiles(
    element_kind: str,
    version: str = "v1",
    elements_root: Path | None = None,
) -> tuple[str, ...]:
    """Return the immutable allow-list of model profiles for an element skill."""
    resolve_element_skill_snapshot(element_kind, version, elements_root)
    directory_name = _element_directory(element_kind)
    root = elements_root or Path(__file__).parents[1] / "elements"
    manifest_path = (root / directory_name / version / "element_manifest.json").resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return tuple(manifest["allowed_model_profiles"])


def resolve_field_allowed_profiles(binding: DomainBinding) -> dict[str, tuple[str, ...]]:
    """Map every declared field in a binding to its element skill's allowed model profiles."""
    contract = binding.element_contract
    cache: dict[str, tuple[str, ...]] = {}
    result: dict[str, tuple[str, ...]] = {}
    for field in contract["fields"]:
        kind = field["kind"]
        if kind not in cache:
            cache[kind] = resolve_element_allowed_profiles(kind)
        result[field["field_id"]] = cache[kind]
    return result


def load_element_cell(binding: DomainBinding, element_kind: str) -> ElementCell:
    """Load one immutable type-by-element bridge record, failing closed."""
    directory_name = _element_directory(element_kind)
    pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
    path = pack / "cells" / f"{directory_name}.json"
    if not path.is_file() or path.is_symlink():
        raise UnknownElementSnapshot(
            f"Missing cell record for {binding.document_type_id}/{element_kind}"
        )
    try:
        cell = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Cell record must be valid JSON: {path}") from exc
    required = {
        "cell_version", "document_type_id", "type_version", "element_kind",
        "applicability", "guidance", "approved_evidence_refs", "executor_config",
    }
    if not isinstance(cell, dict) or set(cell) != required:
        raise ValueError(f"Unsupported cell record shape: {path}")
    if (
        not isinstance(cell["cell_version"], str) or not _IDENTIFIER.fullmatch(cell["cell_version"])
        or cell["document_type_id"] != binding.document_type_id
        or cell["type_version"] != binding.version
        or cell["element_kind"] != element_kind
        or not isinstance(cell["applicability"], dict)
        or not isinstance(cell["guidance"], list)
        or not cell["guidance"]
        or any(not isinstance(item, str) or not item.strip() for item in cell["guidance"])
        or not isinstance(cell["approved_evidence_refs"], list)
        or any(not isinstance(item, str) or not item for item in cell["approved_evidence_refs"])
        or not isinstance(cell["executor_config"], dict)
    ):
        raise ValueError(f"Invalid cell record: {path}")
    _validate_element_executor_config(element_kind, cell["executor_config"])
    return ElementCell(
        ElementCellSnapshotRef(element_kind, cell["cell_version"], hashlib.sha256(path.read_bytes()).hexdigest()),
        cell["executor_config"],
    )


def resolve_element_cell_snapshot(binding: DomainBinding, element_kind: str) -> ElementCellSnapshotRef:
    """Return the immutable cell pin without leaking mutable cell content."""
    return load_element_cell(binding, element_kind).snapshot


def resolve_element_fields(binding: DomainBinding) -> tuple[ResolvedElementField, ...]:
    """Resolve every field to its platform skill and type-specific cell.

    This is the runtime read path.  Candidate generation may propose future
    snapshots, but no runtime path receives writable skill or cell content.
    """
    contract = resolve_element_contract(binding)
    skills: dict[str, ElementSkillSnapshotRef] = {}
    cells: dict[str, ElementCellSnapshotRef] = {}
    resolved: list[ResolvedElementField] = []
    for field in contract["fields"]:
        kind = field["kind"]
        if kind not in skills:
            skills[kind] = resolve_element_skill_snapshot(kind)
            cells[kind] = resolve_element_cell_snapshot(binding, kind)
        resolved.append(ResolvedElementField(field, skills[kind], cells[kind]))
    return tuple(resolved)


def resolve_element_snapshot_refs(
    binding: DomainBinding,
) -> tuple[tuple[ElementSkillSnapshotRef, ...], tuple[ElementCellSnapshotRef, ...]]:
    """Return stable, deduplicated pins for the type's declared element kinds."""
    skills: list[ElementSkillSnapshotRef] = []
    cells: list[ElementCellSnapshotRef] = []
    seen: set[str] = set()
    for resolved in resolve_element_fields(binding):
        kind = resolved.field["kind"]
        if kind in seen:
            continue
        seen.add(kind)
        skills.append(resolved.platform_skill)
        cells.append(resolved.cell)
    return tuple(skills), tuple(cells)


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


def resolve_executable_binding(document_type_id: str, version: str = "v1") -> DomainBinding:
    """Locate the unique executable binding for a modeled document type."""
    matches = [
        binding
        for (sector, doc_type, ver), binding in _BINDINGS.items()
        if doc_type == document_type_id and ver == version
    ]
    if len(matches) != 1:
        raise UnknownTypeSnapshot(
            f"No unique executable binding for document type {document_type_id}/{version}"
        )
    return matches[0]


def resolve_retry_policy(binding: DomainBinding) -> RetryPolicy:
    """Load the registered pack's declarative attempt limits or fail closed."""
    if binding.runtime_retry_policy is not None:
        return binding.runtime_retry_policy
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


def resolve_routing_profile(binding: DomainBinding) -> RoutingProfile:
    """Load the registered pack's type-level routing prior or fail closed."""
    if binding.runtime_routing_profile is not None:
        profile = binding.runtime_routing_profile
        classes = profile.get("field_consequence_class") or {}
        return RoutingProfile(
            str(profile.get("profile_version") or "1"),
            int(profile.get("baseline_tier") or 0),
            int(profile.get("max_document_budget_units") or 0),
            tuple(sorted((str(key), str(value)) for key, value in classes.items())),
        )
    pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
    profile = json.loads((pack / binding.routing_profile_filename).read_text(encoding="utf-8"))
    if not isinstance(profile, dict) or set(profile) != {
        "profile_version", "baseline_tier", "max_document_budget_units", "field_consequence_class"
    }:
        raise ValueError("Routing profile must declare version, baseline tier, budget and field consequence classes")
    if profile["profile_version"] != "1":
        raise ValueError("Unsupported routing profile version")
    if type(profile["baseline_tier"]) is not int or not 0 <= profile["baseline_tier"] <= 3:
        raise ValueError("Routing profile baseline_tier must be an integer from 0 to 3")
    if type(profile["max_document_budget_units"]) is not int or profile["max_document_budget_units"] < 0:
        raise ValueError("Routing profile max_document_budget_units must be a non-negative integer")
    classes = profile["field_consequence_class"]
    if (
        not isinstance(classes, dict)
        or any(not isinstance(field_id, str) or not field_id for field_id in classes)
        or any(consequence not in {"high", "medium", "low"} for consequence in classes.values())
    ):
        raise ValueError("Routing profile field_consequence_class must map field ids to high, medium, or low")
    schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))
    unknown_fields = set(classes) - {field["name"] for field in schema["fields"]}
    if unknown_fields:
        raise ValueError(f"Routing profile references unknown schema fields: {sorted(unknown_fields)}")
    return RoutingProfile(
        profile["profile_version"],
        profile["baseline_tier"],
        profile["max_document_budget_units"],
        tuple(sorted(classes.items())),
    )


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
        optional = {"source_element_id", "source_element_ids", "regex", "boolean_mapping"}
        if not isinstance(field, dict) or not required <= set(field) or set(field) - required - optional:
            raise ValueError("Element declarations must contain field_id, kind and boolean flags")
        field_id = field["field_id"]
        if not isinstance(field_id, str) or field_id not in schema_fields:
            raise ValueError(f"Element contract references unknown schema field: {field_id!r}")
        if field_id in declared:
            raise ValueError(f"Element contract declares a schema field more than once: {field_id}")
        if not isinstance(field["kind"], str) or field["kind"] not in {
            "Text", "Table", "CheckboxMarks", "Presence", "Derived", "FreeText", "Handwriting"
        }:
            raise ValueError(f"Unsupported element kind for {field_id}: {field['kind']!r}")
        if any(type(field[flag]) is not bool for flag in ("evidence_required", "retry_eligible")):
            raise ValueError(f"Element contract flags must be booleans for {field_id}")
        source = field.get("source_element_id")
        sources = field.get("source_element_ids")
        if "source_element_id" in field and (not isinstance(source, str) or not source.strip()):
            raise ValueError(f"Invalid source_element_id for {field_id}")
        if "source_element_ids" in field and (
            not isinstance(sources, list) or not sources
            or any(not isinstance(item, str) or not item.strip() for item in sources)
            or len(set(sources)) != len(sources)
        ):
            raise ValueError(f"Invalid source_element_ids for {field_id}")
        if source is not None and sources is not None:
            raise ValueError(f"Element declaration cannot combine singular and plural source mappings for {field_id}")
        if (source is not None or sources is not None) and field["kind"] not in {
            "Text", "CheckboxMarks", "Presence", "FreeText", "Handwriting"
        }:
            raise ValueError(f"Source mapping is unsupported for {field_id}")
        if field["kind"] == "Handwriting" and source is None:
            raise ValueError(f"Handwriting requires a singular source mapping for {field_id}")
        if field["kind"] == "FreeText" and sources is None:
            raise ValueError(f"FreeText requires a plural source mapping for {field_id}")
        if sources is not None and field["kind"] != "FreeText":
            raise ValueError(f"Plural source mapping is only supported for FreeText: {field_id}")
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


def resolve_packet_manifest(
    sector_id: str, packet_type_id: str, version: str
) -> tuple[PacketManifest, str]:
    """Load a packet policy and its byte-level pin without executing its rules.

    Packet policy is declarative.  The first M3 increment records whether a
    packet has every required document; later rule-pack code may evaluate only
    the already-pinned comparison declarations.
    """
    for value in (sector_id, packet_type_id, version):
        if not _IDENTIFIER.fullmatch(value):
            raise ValueError("Packet identifiers may contain lowercase letters, digits, _ and -")
    root = Path(__file__).parent
    path = (root / sector_id / packet_type_id / version / "packet_manifest.json").resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise UnknownTypeSnapshot(f"Unknown packet manifest: {sector_id}/{packet_type_id}/{version}")
    raw = path.read_bytes()
    try:
        manifest = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Packet manifest must be valid JSON") from exc
    required_keys = {"packet_type_id", "version", "required_document_types", "comparison_rules"}
    optional_keys = {"rulebook_id"}
    if not isinstance(manifest, dict) or not required_keys.issubset(manifest):
        raise ValueError("Packet manifest has an unsupported shape")
    extra_keys = set(manifest) - required_keys - optional_keys
    if extra_keys:
        raise ValueError("Packet manifest has an unsupported shape")
    if manifest["packet_type_id"] != packet_type_id or manifest["version"] != version:
        raise ValueError("Packet manifest identity does not match its path")
    document_types = manifest["required_document_types"]
    if (
        not isinstance(document_types, list)
        or not document_types
        or len(document_types) != len(set(document_types))
        or any(not isinstance(item, str) or not _IDENTIFIER.fullmatch(item) for item in document_types)
    ):
        raise ValueError("Packet required document types must be unique valid identifiers")
    rules = manifest["comparison_rules"]
    if not isinstance(rules, list):
        raise ValueError("Packet comparison_rules must be a list")
    rule_ids: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"rule_id", "version", "depends_on"}:
            raise ValueError("Packet comparison rules have an unsupported shape")
        if not isinstance(rule["rule_id"], str) or not _IDENTIFIER.fullmatch(rule["rule_id"]):
            raise ValueError("Packet comparison rule IDs must be valid identifiers")
        if rule["rule_id"] in rule_ids or not isinstance(rule["version"], str) or not rule["version"]:
            raise ValueError("Packet comparison rules must have unique IDs and versions")
        dependencies = rule["depends_on"]
        if (
            not isinstance(dependencies, list)
            or not dependencies
            or any(item not in document_types for item in dependencies)
        ):
            raise ValueError("Packet comparison rules may depend only on required document types")
        rule_ids.add(rule["rule_id"])
    rulebook_id = manifest.get("rulebook_id", "ucp_isbp_lc_v1")
    if not isinstance(rulebook_id, str) or not _IDENTIFIER.fullmatch(rulebook_id):
        raise ValueError("Packet rulebook_id must be a valid identifier")
    from idp_platform.rules.registry import validate_manifest_rules

    validate_manifest_rules(sector_id, rulebook_id, manifest["comparison_rules"])
    return manifest, hashlib.sha256(raw).hexdigest()

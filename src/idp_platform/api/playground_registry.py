"""Read-only registry snapshot for Studio Explorer (taxonomy + harness packs)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from idp_platform.domains.document_types import all_document_types, profile as type_profile
from idp_platform.domains.registry import (
    _BINDINGS,
    _ELEMENT_DIRECTORIES,
    domain_pack_path,
    resolve_routing_profile,
    resolve_type_snapshot,
)

_ELEMENTS_ROOT = Path(__file__).resolve().parent.parent / "elements"


def _element_manifest_path(kind: str) -> Path:
    folder = _ELEMENT_DIRECTORIES.get(kind)
    if not folder:
        return Path("__missing__")
    return _ELEMENTS_ROOT / folder / "v1" / "element_manifest.json"
from idp_platform.evaluation.routing import _TIER_PROFILES
from idp_platform.runtime.packet_stages import extraction_registered


def _skill_blurb(pack: Path) -> str | None:
    skill = pack / "SKILL.md"
    if not skill.is_file():
        return None
    text = skill.read_text(encoding="utf-8").strip()
    return text[:1200] + ("…" if len(text) > 1200 else "")


def _element_kinds_from_contract(pack: Path) -> list[str]:
    path = pack / "element_contract.json"
    if not path.is_file():
        return []
    doc = json.loads(path.read_text(encoding="utf-8"))
    return sorted({field["kind"] for field in doc.get("fields", []) if isinstance(field, dict) and field.get("kind")})


def _allowed_profiles_for_kinds(kinds: set[str]) -> dict[str, list[str]]:
    profiles: dict[str, set[str]] = {}
    for kind in kinds:
        manifest_path = _element_manifest_path(kind)
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        profiles[kind] = set(manifest.get("allowed_model_profiles") or [])
    merged: dict[str, list[str]] = {}
    for kind, items in profiles.items():
        merged[kind] = sorted(items)
    return merged


def harness_detail(sector_id: str, document_type_id: str, version: str) -> dict[str, Any]:
    pack = domain_pack_path(sector_id, document_type_id, version)
    binding_key = (sector_id, document_type_id, version)
    binding = _BINDINGS.get(binding_key)
    snapshot = resolve_type_snapshot(sector_id, document_type_id, version)
    kinds = set(_element_kinds_from_contract(pack))
    routing = resolve_routing_profile(binding) if binding else None
    fields = []
    contract_path = pack / "element_contract.json"
    if contract_path.is_file():
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        fields = [
            {"field_id": item["field_id"], "kind": item["kind"], "evidence_required": item.get("evidence_required")}
            for item in contract.get("fields", [])
            if isinstance(item, dict) and item.get("field_id")
        ]
    return {
        "sector_id": sector_id,
        "document_type_id": document_type_id,
        "version": version,
        "harness_id": binding.harness_id if binding else None,
        "type_digest": snapshot.digest,
        "executable": binding is not None,
        "skill_summary": _skill_blurb(pack),
        "fields": fields,
        "element_kinds": sorted(kinds),
        "allowed_model_profiles_by_element": _allowed_profiles_for_kinds(kinds),
        "routing_profile": {
            "profile_version": routing.profile_version,
            "baseline_tier": routing.baseline_tier,
            "max_document_budget_units": routing.max_document_budget_units,
        }
        if routing
        else None,
        "rules_version": binding.rules_version if binding else None,
        "fixture_filename": binding.fixture_filename if binding else None,
    }


def build_registry_snapshot(*, settings: Any | None = None) -> dict[str, Any]:
    """Aggregate taxonomy profiles and registered harness metadata for the Studio UI."""
    harness_index: dict[str, list[dict[str, str]]] = {}
    for sector_id, document_type_id, version in sorted(_BINDINGS):
        harness_index.setdefault(document_type_id, []).append(
            {"sector_id": sector_id, "version": version}
        )
    types: list[dict[str, Any]] = []
    for item in all_document_types():
        entry: dict[str, Any] = {
            "type_id": item.type_id,
            "display_name": item.display_name,
            "sector_id": item.sector_id,
            "status": item.status,
            "family": item.family,
            "extraction_supported": extraction_registered(item.type_id),
            "marker_count": len(item.markers),
            "marker_preview": list(item.markers[:3]),
            "aliases": list(item.aliases[:6]),
            "harnesses": harness_index.get(item.type_id, []),
        }
        types.append(entry)
    tier_catalog = [
        {"tier": tier, "profiles": list(profiles)} for tier, profiles in _TIER_PROFILES
    ]
    settings_note = None
    if settings is not None:
        settings_note = {
            "model_provider": settings.model_provider,
            "ollama_structured_model": settings.ollama_structured_model or settings.ollama_model,
            "ollama_vision_model": settings.ollama_vision_model or settings.ollama_model,
            "ollama_base_url": settings.ollama_base_url,
        }
    return {
        "taxonomy_version": "document_types.py",
        "type_count": len(types),
        "modeled_count": sum(1 for t in types if t["status"] == "modeled"),
        "types": types,
        "tier_catalog": tier_catalog,
        "runtime_models": settings_note,
    }


def registry_type_detail(document_type_id: str, *, version: str = "v1") -> dict[str, Any] | None:
    meta = type_profile(document_type_id)
    if meta is None:
        return None
    harnesses = []
    for sector_id, doc_type, ver in sorted(_BINDINGS):
        if doc_type == document_type_id and ver == version:
            harnesses.append(harness_detail(sector_id, doc_type, ver))
    return {
        "profile": {
            "type_id": meta.type_id,
            "display_name": meta.display_name,
            "sector_id": meta.sector_id,
            "status": meta.status,
            "family": meta.family,
            "markers": list(meta.markers),
            "aliases": list(meta.aliases),
            "typical_elements": list(meta.typical_elements),
        },
        "harnesses": harnesses,
    }

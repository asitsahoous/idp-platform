"""Assemble the pinned system prompt from type skill plus cell guidance."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from pathlib import Path

from idp_platform.domains.registry import (
    DomainBinding,
    domain_pack_path,
    element_directory_name,
    resolve_element_skill_snapshot,
)


@dataclass(frozen=True, slots=True)
class PromptSet:
    text: str
    sha256: str


def assemble_prompt_set(binding: DomainBinding) -> PromptSet:
    """Read-only concatenation of the type SKILL.md, platform element skills, and cell guidance.

    The graph never writes these files. The digest is pinned on execution_context
    so a later worker can refuse a pack whose instructional text drifted.
    """
    pack = domain_pack_path(binding.sector_id, binding.document_type_id, binding.version)
    sections: list[str] = []
    skill_path = pack / "SKILL.md"
    if skill_path.is_file():
        sections.append(skill_path.read_text(encoding="utf-8").strip())
    kinds = sorted({field["kind"] for field in binding.element_contract["fields"]})
    elements_root = Path(__file__).resolve().parents[1] / "elements"
    for kind in kinds:
        directory = element_directory_name(kind)
        element_skill = elements_root / directory / "v1" / "SKILL.md"
        if element_skill.is_file():
            sections.append(f"## Platform element {kind}\n{element_skill.read_text(encoding='utf-8').strip()}")
        cell_path = pack / "cells" / f"{directory}.json"
        if cell_path.is_file():
            cell = json.loads(cell_path.read_text(encoding="utf-8"))
            guidance = "\n".join(item.strip() for item in cell.get("guidance") or [] if isinstance(item, str))
            if guidance:
                sections.append(f"## Type cell {kind}\n{guidance}")
        resolve_element_skill_snapshot(kind)
    text = "\n\n".join(sections) or f"{binding.document_type_id}/{binding.version}"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return PromptSet(text, digest)


def prompt_set_sha256(binding: DomainBinding) -> str:
    return assemble_prompt_set(binding).sha256

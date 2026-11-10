"""Trade Finance and sector IDP package manifests."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
_ROOT = Path(__file__).resolve().parent.parent / "domains"


class UnknownIdpPackage(KeyError):
    pass


def _version_dir(version: str) -> str:
    return version if version.startswith("v") else f"v{version}"


def resolve_idp_package(sector_id: str, package_id: str, version: str = "1") -> tuple[dict[str, Any], str]:
    for value in (sector_id, package_id):
        if not _IDENTIFIER.fullmatch(value):
            raise ValueError("IDP package identifiers use lowercase letters, digits, _ and -")
    path = (_ROOT / sector_id / package_id / _version_dir(version) / "package.json").resolve()
    if not path.is_relative_to(_ROOT.resolve()) or not path.is_file():
        raise UnknownIdpPackage(f"Unknown IDP package: {sector_id}/{package_id}")
    raw = path.read_bytes()
    package = json.loads(raw)
    if package.get("package_id") != package_id or package.get("sector_id") != sector_id:
        raise ValueError("IDP package identity mismatch")
    return package, hashlib.sha256(raw).hexdigest()


def list_idp_packages() -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    if not _ROOT.is_dir():
        return items
    for sector in sorted(p for p in _ROOT.iterdir() if p.is_dir()):
        for package_dir in sorted(p for p in sector.iterdir() if p.is_dir() and p.name.endswith("_idp")):
            pkg_path = package_dir / "v1" / "package.json"
            if not pkg_path.is_file():
                continue
            try:
                pkg, digest = resolve_idp_package(sector.name, package_dir.name, "1")
            except (ValueError, UnknownIdpPackage, json.JSONDecodeError):
                continue
            items.append({
                "sector_id": sector.name,
                "package_id": package_dir.name,
                "version": pkg.get("version", "1"),
                "display_name": pkg.get("display_name", package_dir.name),
                "digest": digest,
                "document_type_count": str(pkg.get("document_type_count", "")),
            })
    return items

"""Resolve immutable domain-pack snapshots from the local repository."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from idp_platform.contracts.base import TypeSnapshotRef

_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")


class UnknownTypeSnapshot(LookupError):
    pass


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

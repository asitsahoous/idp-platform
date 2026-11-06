"""Artifact store port and local filesystem implementation."""

from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from idp_platform.contracts.base import ArtifactRef


class ArtifactStore(Protocol):
    def put(self, artifact_id: str, data: bytes, media_type: str) -> ArtifactRef: ...

    def get(self, ref: ArtifactRef) -> bytes: ...


@dataclass(frozen=True, slots=True)
class LocalFilesystemArtifactStore:
    """Create-only, content-verified artifact storage for local development."""

    root: Path

    def put(self, artifact_id: str, data: bytes, media_type: str) -> ArtifactRef:
        digest = hashlib.sha256(data).hexdigest()
        target = self._path_for(artifact_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                # Hard-link publication is atomic and refuses to replace an
                # existing immutable object.
                os.link(temporary, target)
                if os.name != "nt":
                    # Windows cannot open a directory for fsync; NTFS journals
                    # the link operation itself.
                    directory_fd = os.open(target.parent, os.O_RDONLY)
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
            except FileExistsError:
                existing = target.read_bytes()
                if hashlib.sha256(existing).hexdigest() != digest:
                    raise ValueError(
                        f"Artifact ID already exists with different content: {artifact_id}"
                    )
        finally:
            temporary.unlink(missing_ok=True)
        return ArtifactRef(
            artifact_id=artifact_id,
            sha256=digest,
            media_type=media_type,
            byte_length=len(data),
        )

    def get(self, ref: ArtifactRef) -> bytes:
        data = self._path_for(ref.artifact_id).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != ref.sha256:
            raise ValueError(f"Artifact digest mismatch: {ref.artifact_id}")
        if len(data) != ref.byte_length:
            raise ValueError(f"Artifact length mismatch: {ref.artifact_id}")
        return data

    def get_by_digest(self, artifact_id: str, sha256: str) -> bytes:
        """Read an artifact whose length is unknown, still verifying its digest."""
        data = self._path_for(artifact_id).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ValueError(f"Artifact digest mismatch: {artifact_id}")
        return data

    def _path_for(self, artifact_id: str) -> Path:
        if not artifact_id or any(part in {"", ".", ".."} for part in artifact_id.split("/")):
            raise ValueError("artifact_id must be a safe relative path")
        path = (self.root / artifact_id).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise ValueError("artifact_id escapes the artifact root")
        return path


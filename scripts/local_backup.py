#!/usr/bin/env python3
"""Safe local PostgreSQL and filesystem artifact backup/restore helper."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg.conninfo import conninfo_to_dict


REPOSITORY_ROOT = Path(__file__).resolve().parent.parent


def database_name(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ValueError("Database URL must be a PostgreSQL URL")
    try:
        name = conninfo_to_dict(url).get("dbname")
    except psycopg.Error as exc:
        raise ValueError("Invalid PostgreSQL database URL") from exc
    if not name:
        raise ValueError("Database name is missing from the database URL")
    return name


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def payload_files(root: Path) -> list[Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Artifact root must be a real directory: {root}")
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not supported: {path}")
        if path.is_file():
            files.append(path)
        elif not path.is_dir():
            raise ValueError(f"Unsupported artifact entry: {path}")
    return files


def manifest_lines(destination: Path) -> list[str]:
    lines = []
    for path in [destination / "database.dump", *payload_files(destination / "artifacts")]:
        lines.append(f"{sha256(path)}  {path.relative_to(destination).as_posix()}")
    return lines


def verify(destination: Path) -> None:
    if destination.is_symlink() or not destination.is_dir():
        raise ValueError("Backup destination must be a real directory")
    if {path.name for path in destination.iterdir()} != {"SHA256SUMS", "database.dump", "artifacts"}:
        raise ValueError("Backup inventory contains missing or unexpected top-level entries")
    manifest = destination / "SHA256SUMS"
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError("SHA256SUMS is missing or unsafe")
    dump = destination / "database.dump"
    if dump.is_symlink() or not dump.is_file():
        raise ValueError("database.dump is missing or unsafe")
    expected = manifest.read_text(encoding="utf-8").splitlines()
    actual = manifest_lines(destination)
    if expected != actual:
        raise ValueError("Backup inventory or checksum mismatch")
    subprocess.run(["pg_restore", "--list", str(destination / "database.dump")], check=True, stdout=subprocess.DEVNULL)


def backup(destination: Path, source: Path, url: str) -> None:
    if source.is_symlink() or not source.is_dir():
        raise ValueError(f"Artifact root must be a real directory: {source}")
    payload_files(source)
    if destination.is_symlink():
        raise ValueError("Backup destination must not be a symlink")
    source = source.resolve()
    destination = destination.resolve()
    if paths_overlap(destination, REPOSITORY_ROOT):
        raise ValueError("Backup destination must be outside the repository")
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Backup destination and artifact source must not contain one another")
    if destination.exists():
        if not destination.is_dir() or any(destination.iterdir()):
            raise ValueError("Backup destination must be a new or empty directory")
    else:
        destination.mkdir(parents=True, mode=0o700)
    os.chmod(destination, 0o700)
    (destination / "artifacts").mkdir(mode=0o700)
    subprocess.run(["pg_dump", "--format=custom", "--file", str(destination / "database.dump"), url], check=True)
    shutil.copytree(source, destination / "artifacts", dirs_exist_ok=True, symlinks=True, copy_function=shutil.copy2)
    (destination / "SHA256SUMS").write_text("\n".join(manifest_lines(destination)) + "\n", encoding="utf-8")
    os.chmod(destination / "SHA256SUMS", 0o600)
    verify(destination)


def paths_overlap(first: Path, second: Path) -> bool:
    first = first.resolve()
    second = second.resolve()
    return first == second or first in second.parents or second in first.parents


def database_has_user_objects(connection: psycopg.Connection) -> bool:
    """Reject pre-existing schemas, relations, functions, types and extensions."""
    return connection.execute(
        """
        SELECT
            EXISTS (
                SELECT 1 FROM pg_namespace n
                WHERE n.nspname !~ '^pg_' AND n.nspname NOT IN ('public', 'information_schema')
            ) OR EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
            ) OR EXISTS (
                SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
            ) OR EXISTS (
                SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
                WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
            ) OR EXISTS (
                SELECT 1 FROM pg_extension e WHERE e.extname <> 'plpgsql'
            )
        """
    ).fetchone()[0]


def restore(
    destination: Path,
    target_url: str,
    artifact_root: Path,
    *,
    source_url: str,
    active_artifact_root: Path,
) -> None:
    name = database_name(target_url)
    if not name.startswith("idp_restore_") or name in {"postgres", "template0", "template1"}:
        raise ValueError("Restore target database name must start with idp_restore_")
    if name == database_name(source_url):
        raise ValueError("Refusing to restore into the configured source database")
    if not active_artifact_root.is_absolute() or not artifact_root.is_absolute():
        raise ValueError("Active and restore artifact roots must be absolute paths")
    if paths_overlap(artifact_root, REPOSITORY_ROOT):
        raise ValueError("Restore artifact root must be outside the repository")
    if paths_overlap(artifact_root, active_artifact_root):
        raise ValueError("Restore artifact root must not overlap the active artifact root")
    if paths_overlap(artifact_root, destination):
        raise ValueError("Restore artifact root must not overlap the backup")
    if artifact_root.is_symlink() or artifact_root.exists():
        raise ValueError("Restore artifact root must be a new path")
    verify(destination)
    # pg_restore --clean is intentionally absent: only restore into a confirmed empty database.
    with psycopg.connect(target_url) as connection:
        existing = database_has_user_objects(connection)
    if existing:
        raise ValueError("Restore target database is not empty")
    artifact_root.parent.mkdir(parents=True, exist_ok=True)
    # Copy first so filesystem errors or an existing target cannot occur after
    # pg_restore has already modified the isolated database.
    shutil.copytree(destination / "artifacts", artifact_root, symlinks=True, copy_function=shutil.copy2)
    expected = [line for line in (destination / "SHA256SUMS").read_text(encoding="utf-8").splitlines() if "  artifacts/" in line]
    actual = [f"{sha256(path)}  artifacts/{path.relative_to(artifact_root).as_posix()}" for path in payload_files(artifact_root)]
    if expected != actual:
        raise ValueError("Copied artifact inventory or checksum mismatch")
    subprocess.run(["pg_restore", "--no-owner", "--no-privileges", "--dbname", target_url, str(destination / "database.dump")], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    for action in ("backup", "verify"):
        command = subparsers.add_parser(action)
        command.add_argument("--destination", type=Path, required=True)
    restore_parser = subparsers.add_parser("restore")
    restore_parser.add_argument("--destination", type=Path, required=True)
    restore_parser.add_argument("--artifact-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        destination = args.destination
        if args.action == "verify":
            verify(destination)
        elif args.action == "backup":
            backup(destination, Path(os.environ.get("IDP_ARTIFACT_ROOT", ".data/artifacts")), os.environ["IDP_DATABASE_URL"])
        else:
            restore(
                destination,
                os.environ["IDP_RESTORE_DATABASE_URL"],
                args.artifact_root,
                source_url=os.environ["IDP_DATABASE_URL"],
                active_artifact_root=Path(os.environ["IDP_ARTIFACT_ROOT"]),
            )
    except (KeyError, OSError, ValueError, psycopg.Error, subprocess.CalledProcessError) as exc:
        print(f"local backup error: {exc}", file=sys.stderr)
        return 2
    print(f"{args.action} completed: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

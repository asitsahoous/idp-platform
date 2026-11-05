"""PostgreSQL pool and checksum-verified SQL migration runner."""

from __future__ import annotations

import hashlib
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def create_pool(database_url: str) -> ConnectionPool:
    pool = ConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=8,
        kwargs={"row_factory": dict_row},
        open=False,
    )
    pool.open(wait=True)
    return pool


def apply_migrations(database_url: str, migration_dir: Path | None = None) -> list[str]:
    directory = migration_dir or Path(__file__).parent / "migrations"
    migrations = sorted(directory.glob("*.sql"))
    applied: list[str] = []
    with psycopg.connect(database_url, row_factory=dict_row, autocommit=True) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version TEXT PRIMARY KEY, checksum TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        for migration in migrations:
            sql = migration.read_text(encoding="utf-8")
            version = migration.name
            checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
            recorded = conn.execute(
                "SELECT checksum FROM schema_migrations WHERE version = %s", (version,)
            ).fetchone()
            if recorded:
                if recorded["checksum"] != checksum:
                    raise RuntimeError(f"Applied migration was modified: {version}")
                continue
            with conn.transaction():
                conn.execute(sql, prepare=False)
                conn.execute(
                    "INSERT INTO schema_migrations(version, checksum) VALUES (%s, %s)",
                    (version, checksum),
                )
            applied.append(version)
    return applied


@contextmanager
def pooled_connection(pool: ConnectionPool) -> Iterator[psycopg.Connection]:
    with pool.connection() as connection:
        yield connection

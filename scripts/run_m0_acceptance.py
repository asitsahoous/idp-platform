#!/usr/bin/env python3
"""Provision and run M0 acceptance tests against a fresh local PostgreSQL DB.

The database is intentionally retained after the run for audit and debugging.
It is always named ``idp_acceptance_<uuid>`` and the tests reject every other
database name, including the normal local ``idp`` database.
"""

from __future__ import annotations

import os
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import psycopg
from psycopg import sql


# A socket URL uses the operating-system PostgreSQL role (for example, the
# local administrator configured by Homebrew).  The application role is
# intentionally not assumed to have CREATEDB.
DEFAULT_MAINTENANCE_URL = "postgresql:///postgres"


def _isolated_url(maintenance_url: str, database_name: str) -> str:
    parsed = urlsplit(maintenance_url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise RuntimeError("IDP_ACCEPTANCE_MAINTENANCE_URL must be a PostgreSQL URL")
    if not parsed.netloc:
        return f"{parsed.scheme}:///{database_name}" + (f"?{parsed.query}" if parsed.query else "")
    return urlunsplit((parsed.scheme, parsed.netloc, f"/{database_name}", parsed.query, ""))


def main() -> int:
    maintenance_url = os.environ.get("IDP_ACCEPTANCE_MAINTENANCE_URL", DEFAULT_MAINTENANCE_URL)
    database_name = f"idp_acceptance_{uuid4().hex}"
    database_url = _isolated_url(maintenance_url, database_name)
    with psycopg.connect(maintenance_url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
    environment = {**os.environ, "IDP_ACCEPTANCE_DATABASE_URL": database_url}
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests/acceptance", "-p", "test_*.py", "-v"]
    print(f"M0 acceptance database: {database_name} (retained after this run)")
    return subprocess.run(command, env=environment, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())

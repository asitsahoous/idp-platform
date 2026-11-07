#!/usr/bin/env python3
"""Validate the local Docker Compose stack definition without starting containers."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    compose = root / "docker-compose.yml"
    prometheus = root / "deploy" / "prometheus.yml"
    example = root / "deploy" / "compose.env.example"
    missing = [p for p in (compose, prometheus, example) if not p.is_file()]
    if missing:
        for path in missing:
            print(f"missing: {path}", file=sys.stderr)
        return 1
    text = compose.read_text(encoding="utf-8")
    for service in ("postgres", "api", "worker", "ollama", "prometheus"):
        if f"{service}:" not in text:
            print(f"docker-compose.yml must define service {service}", file=sys.stderr)
            return 1
    try:
        env = {
            **dict(__import__("os").environ),
            "IDP_POSTGRES_PASSWORD": "acceptance-compose-smoke",
            "IDP_OIDC_ISSUER": "https://idp.example.invalid",
            "IDP_OIDC_JWKS_URL": "https://idp.example.invalid/.well-known/jwks.json",
        }
        subprocess.run(
            ["docker", "compose", "--env-file", str(example), "-f", str(compose), "config"],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
        print("docker compose config: OK")
    except FileNotFoundError:
        print("docker not installed; skipped compose config render (file presence OK)")
    except subprocess.CalledProcessError as exc:
        print(exc.stderr or exc.stdout or "docker compose config failed", file=sys.stderr)
        return exc.returncode or 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Print markdown paths for Drive sync (run by agent via Google-drive MCP create_file)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = [
    ("Platform Status 2026-11-10", ROOT / "docs/archive/platform-status-2026-11-10.md"),
    ("GitHub Engineering Sync Manifest", ROOT / "docs/github-engineering-sync-manifest.md"),
    ("E2E Verification Runbook", ROOT / "docs/e2e-verification.md"),
    ("Drive UX Completion Checklist", ROOT / "docs/archive/drive-ux-completion-checklist.md"),
    ("Drive UX Journey Scripts A-E", ROOT / "docs/drive-ux-journey-scripts.md"),
    ("Drive UX Screen Traceability", ROOT / "docs/drive-ux-screen-traceability.md"),
    ("Coding Agent Handoff (idp-platform)", ROOT / "CURSOR_HANDOFF.md"),
]

if __name__ == "__main__":
    for title, path in MANIFEST:
        print(f"=== {title} === {path}")
        print(path.read_text(encoding="utf-8"))
        print()

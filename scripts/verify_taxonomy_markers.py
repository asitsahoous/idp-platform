#!/usr/bin/env python3
"""Verify document-type taxonomy registry invariants (markers, modeled vs extraction)."""

from __future__ import annotations

import sys


def main() -> int:
    from idp_platform.domains.document_types import (
        all_document_types,
        classification_markers,
        modeled_document_types,
    )
    from idp_platform.runtime.packet_stages import extraction_registered

    failures = 0
    profiles = all_document_types()
    for profile in profiles:
        if profile.status == "modeled":
            if not profile.markers:
                print(f"FAIL {profile.type_id}: modeled type requires markers", file=sys.stderr)
                failures += 1
            if not extraction_registered(profile.type_id):
                print(f"FAIL {profile.type_id}: modeled but not extraction_registered", file=sys.stderr)
                failures += 1
        elif profile.family == "review":
            if profile.markers or profile.type_id in classification_markers():
                print(f"FAIL {profile.type_id}: review pseudo-type must not be a classifier candidate", file=sys.stderr)
                failures += 1
            if profile.status != "recognized" or extraction_registered(profile.type_id):
                print(f"FAIL {profile.type_id}: review pseudo-type must be recognized-only and unextractable", file=sys.stderr)
                failures += 1
        elif profile.status == "recognized":
            if not profile.markers:
                print(f"FAIL {profile.type_id}: recognized type requires markers", file=sys.stderr)
                failures += 1
            if extraction_registered(profile.type_id) and profile.type_id not in modeled_document_types():
                print(f"FAIL {profile.type_id}: extraction_registered but status is recognized", file=sys.stderr)
                failures += 1
        else:
            print(f"FAIL {profile.type_id}: unknown status {profile.status}", file=sys.stderr)
            failures += 1

    modeled = len(modeled_document_types())
    if failures:
        print(f"taxonomy verification failed ({failures} issues)", file=sys.stderr)
        return 1
    print(f"taxonomy OK ({len(profiles)} profiles, {modeled} modeled extraction)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

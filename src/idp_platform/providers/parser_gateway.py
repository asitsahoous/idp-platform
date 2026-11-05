"""Parser boundary for normalized page/element artifacts."""

from __future__ import annotations

import json
from typing import Any, Protocol

from idp_platform.contracts.base import ArtifactRef


class ParserGateway(Protocol):
    """Convert immutable source bytes into the platform's canonical parse shape."""

    def parse(self, source: ArtifactRef, content: bytes) -> dict[str, Any]: ...


class SavedParseArtifactParser:
    """M1 adapter that accepts a previously produced canonical parse JSON."""

    def parse(self, source: ArtifactRef, content: bytes) -> dict[str, Any]:
        if source.media_type not in {"application/json", "application/vnd.idp.parse+json"}:
            raise ValueError("M1 accepts saved parse-artifact JSON; no PDF or image parser is configured")
        try:
            document = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("M1 input is not valid canonical parse-artifact JSON") from exc
        if (
            not isinstance(document, dict)
            or not isinstance(document.get("pages"), list)
            or not isinstance(document.get("elements"), list)
        ):
            raise ValueError("M1 parse artifact must contain pages[] and elements[]")
        return document

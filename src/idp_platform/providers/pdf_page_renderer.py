"""Render one PDF page to PNG out-of-process (pypdfium2 ships with Docling; no new dependency).

The API process never parses an untrusted PDF itself: this module runs as a child with a wall-clock
timeout, byte/page/pixel limits and a scrubbed environment, like the Docling sandbox.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RenderLimits:
    max_bytes: int = 50 * 1024 * 1024
    max_pages: int = 100
    max_side_pixels: int = 2200
    timeout_seconds: int = 30


@dataclass(frozen=True, slots=True)
class RenderedPage:
    png: bytes
    page_count: int
    width_points: float
    height_points: float


def render_pdf_page(content: bytes, page: int, limits: RenderLimits = RenderLimits()) -> RenderedPage:
    """Return page ``page`` (1-based) as PNG plus its size in PDF points (the parse coordinate unit)."""
    if not content.startswith(b"%PDF-") or len(content) > limits.max_bytes:
        raise ValueError("Source is not a renderable PDF")
    if page < 1 or page > limits.max_pages:
        raise ValueError("Page is outside the renderable range")
    with tempfile.TemporaryDirectory(prefix="idp-render-") as directory:
        root = Path(directory)
        source, output = root / "source.pdf", root / "page.png"
        source.write_bytes(content)
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": os.environ.get("PYTHONPATH", "")}
        if os.name == "nt":
            env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
        try:
            done = subprocess.run(
                [sys.executable, "-m", "idp_platform.providers.pdf_page_renderer", str(source), str(output),
                 str(page), str(limits.max_side_pixels), str(limits.max_pages)],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=limits.timeout_seconds, check=False, env=env)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("PDF page rendering timed out") from exc
        if done.returncode != 0 or not output.is_file():
            raise ValueError("PDF page could not be rendered")
        meta = json.loads(done.stdout.decode("utf-8").strip().splitlines()[-1])
        return RenderedPage(output.read_bytes(), int(meta["pages"]), float(meta["width"]), float(meta["height"]))


def _child(argv: list[str]) -> int:
    import pypdfium2 as pdfium

    source, output, page, max_side, max_pages = argv[0], argv[1], int(argv[2]), int(argv[3]), int(argv[4])
    document = pdfium.PdfDocument(source)
    try:
        count = len(document)
        if count > max_pages or page > count:
            return 3
        item = document[page - 1]
        width, height = item.get_size()
        scale = min(2.0, max_side / max(width, height))
        item.render(scale=scale).to_pil().convert("RGB").save(output, format="PNG")
        print(json.dumps({"pages": count, "width": width, "height": height}))
        return 0
    finally:
        document.close()


if __name__ == "__main__":
    raise SystemExit(_child(sys.argv[1:]))

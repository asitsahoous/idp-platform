"""Convert the continual-learning master guide (docx) into one self-contained HTML file.

Run after scripts/build_cl_master_docx.py:

    uv run --with mammoth python scripts/build_cl_master_html.py

Images are embedded as data URIs so the HTML can be shared as a single file.
"""

from __future__ import annotations

import html
from pathlib import Path

import mammoth

ROOT = Path(__file__).resolve().parents[1]
DOCX = ROOT / "docs" / "IDP_Continual_Learning_Master_Guide.docx"
OUT = ROOT / "docs" / "IDP_Continual_Learning_Master_Guide.html"

CSS = """
body { font-family: -apple-system, Segoe UI, Calibri, Helvetica, Arial, sans-serif; color: #1f2937;
       max-width: 980px; margin: 32px auto; padding: 0 24px; line-height: 1.5; font-size: 16px; }
h1 { color: #0f2440; font-size: 1.6em; border-bottom: 2px solid #dce6f1; padding-bottom: 6px; margin-top: 2em; }
h2 { color: #0f2440; font-size: 1.2em; margin-top: 1.6em; }
table { border-collapse: collapse; width: 100%; margin: 12px 0 20px; font-size: 0.88em; }
th, td { border: 1px solid #cbd5e1; padding: 6px 8px; vertical-align: top; text-align: left; }
th { background: #dce6f1; }
img { max-width: 100%; height: auto; display: block; margin: 16px auto 6px; border: 1px solid #e2e8f0; }
a { color: #1d4ed8; }
code { font-family: Consolas, Menlo, monospace; font-size: 0.9em; background: #f1f5f9; padding: 1px 4px; border-radius: 3px; }
p { margin: 0.6em 0; }
"""


def build() -> Path:
    with DOCX.open("rb") as fh:
        result = mammoth.convert_to_html(fh)
    for message in result.messages:
        print(f"mammoth {message.type}: {message.message}")
    title = "IDP Continual Learning Harness: Master Guide"
    document = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(title)}</title>\n"
        f"<style>{CSS}</style>\n</head>\n<body>\n{result.value}\n</body>\n</html>\n"
    )
    OUT.write_text(document, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())

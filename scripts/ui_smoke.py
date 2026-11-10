#!/usr/bin/env python3
"""Drive the real playground UI in headless Edge/Chrome against a live uvicorn server (CDP, no extra deps).

Seeds data over HTTP with the local HS256 test identity, signs in through the page's own token form,
and checks that views render, the strict CSP is never violated, and the PDF page image really loads.
Run against a fresh idp_acceptance_* database. Exit code 0 = every check passed.
"""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
KEY = "acceptance-test-key-which-is-at-least-32-bytes"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            "/usr/bin/chromium", "/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def run_browser(browser: str, base: str, token: str, pdf_run: str, json_run: str, shots: Path) -> list[str]:
    import websockets

    port = free_port()
    profile = tempfile.mkdtemp(prefix="idp-ui-smoke-")
    proc = subprocess.Popen([browser, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
                             "--no-first-run", "--disable-gpu", "--window-size=1400,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    problems: list[str] = []
    try:
        target = None
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                target = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.5)
        if target is None:
            return ["browser did not expose a debugging endpoint"]
        async with websockets.connect(target["webSocketDebuggerUrl"], max_size=64 * 1024 * 1024) as ws:
            counter = 0
            console: list[str] = []

            async def call(method, **params):
                nonlocal counter
                counter += 1
                mine = counter
                await ws.send(json.dumps({"id": mine, "method": method, "params": params}))
                while True:
                    message = json.loads(await ws.recv())
                    if message.get("id") == mine:
                        return message.get("result", message.get("error"))
                    if message.get("method") == "Log.entryAdded":
                        entry = message["params"]["entry"]
                        if entry["level"] in {"error", "warning"}:
                            console.append(f'{entry["source"]}: {entry["text"]}')
                    elif message.get("method") == "Runtime.exceptionThrown":
                        console.append("exception: " + message["params"]["exceptionDetails"].get("text", "") + " "
                                       + json.dumps(message["params"]["exceptionDetails"].get("exception", {}).get("description", "")))

            async def evaluate(expression):
                result = await call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
                return (result.get("result") or {}).get("value")

            async def wait_for(expression, seconds=20):
                end = time.time() + seconds
                while time.time() < end:
                    if await evaluate(expression):
                        return True
                    await asyncio.sleep(0.4)
                return False

            async def shot(name):
                data = await call("Page.captureScreenshot", format="png")
                (shots / f"{name}.png").write_bytes(__import__("base64").b64decode(data["data"]))

            await call("Page.enable"); await call("Runtime.enable"); await call("Log.enable")
            await call("Page.navigate", url=base + "/playground")
            if not await wait_for("document.readyState=='complete' && !!document.getElementById('token')"):
                return ["shell did not render"]
            await evaluate(f"document.getElementById('token').value={json.dumps(token)};"
                           "document.getElementById('token-form').requestSubmit(); true")
            await evaluate("[...document.querySelectorAll('#tabs button')].find(b=>b.innerText.trim()==='Process')?.click(); true")
            await asyncio.sleep(0.5)
            text = (await evaluate("document.getElementById('view').innerText")) or ""
            for needle in ("Document", "Guided journeys", "mixed_lc"):
                if needle not in text:
                    problems.append(f"process hub is missing '{needle}'")
            await evaluate("[...document.querySelectorAll('#tabs button')].find(b=>b.innerText.trim()==='Jobs')?.click(); true")
            if not await wait_for("document.querySelector('#view table') !== null", 25):
                problems.append("jobs table did not render after sign-in")
            await shot("queue")
            # Open each seeded run through the UI's own row click.
            for label, run_id in (("json-run", json_run), ("pdf-run", pdf_run)):
                opened = await evaluate(
                    f"(()=>{{const row=[...document.querySelectorAll('#view tbody tr')].find(r=>r.innerText.includes({json.dumps(run_id[:8])}));"
                    f"if(row){{const btn=row.querySelector('button'); if(btn){{btn.click(); return true;}}}}"
                    f"location.hash='#/jobs/{run_id}?lens=extract'; return true;}})()")
                if not opened:
                    problems.append(f"{label}: could not open run")
                    continue
                await asyncio.sleep(0.5)
                if not await wait_for("document.querySelector('#view .stagebar') !== null"):
                    problems.append(f"{label}: run view did not render")
                    continue
                await asyncio.sleep(1.5)
                if label == "pdf-run":
                    loaded = await wait_for("(()=>{const i=document.querySelector('#view .stage img');return !!i && i.complete && i.naturalWidth>0 && i.src.startsWith('blob:');})()", 20)
                    if not loaded:
                        problems.append("pdf-run: the rendered PDF page image did not load (blob:)")
                    if not await evaluate("!!document.querySelector('#view canvas.overlay')"):
                        problems.append("pdf-run: no overlay canvas")
                    await shot("pdf-run")
                else:
                    await shot("json-run")
                    pins_text = await evaluate("document.getElementById('view').innerText") or ""
                    if "Epic 05" not in pins_text and "Pinned components" not in pins_text:
                        problems.append("json-run: provenance/pins section missing")
                await evaluate("[...document.querySelectorAll('#view button')].find(b=>b.innerText.includes('All jobs')||b.innerText.includes('Back to Process'))?.click(); true")
                await wait_for("document.querySelector('#view table') !== null")
            for tab in ("Packets", "Evaluate", "Govern", "Integrate"):
                await evaluate(f"[...document.querySelectorAll('#tabs button, #tabs a')].find(b=>b.innerText.trim()==={json.dumps(tab)})?.click(); true")
                await asyncio.sleep(1.0)
                if not (await evaluate("document.getElementById('view').innerText") or "").strip():
                    problems.append(f"tab {tab} rendered nothing")
            await shot("final")
            # Console: any CSP violation or exception is a failure; the token must not be in localStorage/URL.
            ignored = ("favicon", "404 (Not Found)")
            problems += [f"console: {line}" for line in console if not any(x in line for x in ignored)]
            if await evaluate("JSON.stringify(Object.keys(localStorage))") != "[]":
                problems.append("localStorage is not empty")
            if token in (await evaluate("location.href") or ""):
                problems.append("token leaked into the URL")
            if not await evaluate("sessionStorage.length > 0"):
                problems.append("token is not in sessionStorage")
    finally:
        proc.kill()
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--screenshots", type=Path, default=Path(tempfile.gettempdir()) / "idp-ui-smoke")
    parser.add_argument("--browser")
    args = parser.parse_args()
    browser = args.browser or next((b for b in BROWSERS if Path(b).exists()), None)
    if not browser:
        print("no Chromium-family browser found"); return 2
    args.screenshots.mkdir(parents=True, exist_ok=True)
    artifacts = tempfile.TemporaryDirectory(prefix="idp-ui-smoke-art-")
    env = {**os.environ, "IDP_DATABASE_URL": args.database_url, "IDP_ENV": "test", "IDP_OIDC_TEST_MODE": "true",
           "IDP_OIDC_HS256_TEST_KEY": KEY, "IDP_ARTIFACT_ROOT": artifacts.name}
    os.environ.update(env)
    import httpx
    import pypdfium2 as pdfium

    from idp_platform.auth import mint_local_test_token
    from idp_platform.config import Settings
    from idp_platform.domains.registry import domain_pack_path, resolve_domain_binding
    from idp_platform.runtime.worker import LocalWorker

    tenant = f"ui-smoke-{uuid4().hex[:8]}"
    token = mint_local_test_token(key=KEY, issuer="https://local-idp.test", audience="idp-platform", subject="smoke-user",
                                  tenant_id=tenant, roles=("operator", "reviewer", "admin"), expires_in_seconds=3600)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "idp_platform.api.app:app", "--host", "127.0.0.1", "--port", str(port),
                               "--log-level", "warning"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                if urllib.request.urlopen(base + "/readyz").status == 200:
                    break
            except Exception:
                time.sleep(0.5)
        else:
            print("server did not become ready"); return 2
        headers = lambda: {"Authorization": f"Bearer {token}", "Idempotency-Key": uuid4().hex}
        binding = resolve_domain_binding("trade_finance", "commercial_invoice", "v1")
        fixture = (domain_pack_path("trade_finance", "commercial_invoice", "v1") / binding.fixture_filename).read_bytes()
        form = {"sector_id": "trade_finance", "document_type_id": "commercial_invoice", "type_version": "v1"}
        json_run = httpx.post(base + "/v1/packages", headers=headers(), data=form,
                              files={"file": ("p.json", fixture, "application/vnd.idp.parse+json")}).json()["run_id"]
        document = pdfium.PdfDocument.new(); document.new_page(612, 792); document.new_page(612, 792)
        buffer = io.BytesIO(); document.save(buffer)
        pdf_run = httpx.post(base + "/v1/packages", headers=headers(), data=form,
                             files={"file": ("d.pdf", buffer.getvalue(), "application/pdf")}).json()["run_id"]
        settings = Settings(database_url=args.database_url, artifact_root=Path(artifacts.name))

        class FixtureAsDoclingParser:
            """Harness stub: Docling cannot run offline here, so the pinned fixture parse is re-bound to the PDF's
            digest. It gives the PDF run real evidence regions so the review pane (and page render) can be exercised."""

            def parse(self, source, content):
                return {**json.loads(fixture), "source_artifact_id": source.artifact_id, "source_sha256": source.sha256}

        import idp_platform.runtime.worker as worker_module
        worker_module.DoclingSandboxParser = FixtureAsDoclingParser
        for _ in range(20):
            LocalWorker(settings, owner_id="ui-smoke").run_once()
        for run in (json_run, pdf_run):
            httpx.post(base + f"/v1/playground/runs/{run}/occurrences", headers={"Authorization": f"Bearer {token}"})
        problems = asyncio.run(run_browser(browser, base, token, pdf_run, json_run, args.screenshots))
    finally:
        server.kill()
        artifacts.cleanup()
    print(json.dumps({"browser": Path(browser).name, "problems": problems, "screenshots": str(args.screenshots)}, indent=1))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

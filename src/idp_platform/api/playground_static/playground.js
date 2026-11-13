"use strict";
// Local playground UI. All server data is rendered as text nodes only (no HTML-parsing
// APIs, no inline styles). Identity comes from the bearer token; nothing here asserts a tenant or reviewer.
const view = document.getElementById("view");
const tabs = document.getElementById("tabs");
const who = document.getElementById("who");
let timer = null;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

const token = () => sessionStorage.getItem("idp-token") || "";

function idempotencyKey() {
  if (crypto.randomUUID) return crypto.randomUUID();
  return String(Date.now()) + "-" + Math.random().toString(16).slice(2);
}

async function mintDevTokenIfEnabled() {
  if (token()) return true;
  let enabled = false;
  try {
    const caps = await fetch("/v1/playground/capabilities");
    if (caps.ok) enabled = !!(await caps.json()).dev_token_enabled;
  } catch (e) { /* stay unauthenticated */ }
  if (!enabled) return false;
  const response = await fetch("/v1/playground/dev-token", { method: "POST", headers: { "X-Studio-Tenant": "studio-tenant" } });
  if (!response.ok) return false;
  const body = await response.json();
  sessionStorage.setItem("idp-token", body.token);
  who.textContent = "Dev token stored (expires in " + body.expires_in_seconds + "s).";
  return true;
}

function requirePlaygroundToken(notice) {
  if (token()) return true;
  const msg = "Mint a dev token or paste a Bearer JWT, click Use token, then run a sample.";
  if (notice) setNotice(notice, msg, true);
  else fail(new Error(msg));
  const field = document.getElementById("token");
  if (field) field.focus();
  const whoEl = document.getElementById("who");
  if (whoEl) whoEl.textContent = msg;
  const mint = document.getElementById("dev-token");
  if (mint && !mint.classList.contains("hidden")) mint.focus();
  return false;
}

async function api(path, options = {}) {
  const headers = { Authorization: "Bearer " + token(), ...(options.headers || {}) };
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let detail = response.statusText;
    try { detail = (await response.json()).detail || detail; } catch (e) { /* not JSON */ }
    throw new Error(response.status + ": " + (typeof detail === "string" ? detail : JSON.stringify(detail)));
  }
  return response;
}

const json = async (path) => (await api(path)).json();
const pretty = (value) => JSON.stringify(value, null, 2);
const short = (text) => (text ? String(text).slice(0, 12) : "");
const textOf = (v) => (v === null || v === undefined ? "null" : typeof v === "string" ? v : JSON.stringify(v));
const chip = (text, kind) => el("span", { class: "chip " + (kind || "neutral") }, text);

function studioWarnBanner() {
  return el("div", { class: "studio-warn" },
    el("strong", {}, "Local Studio."),
    " Authenticate with a Bearer JWT (mint below). Hosted signup and outcome pricing are contract scope (Drive Epic 4 / 6.5) — not enabled here. Review and promotion stay governed.");
}

const PARKED_EPIC_LINKS = [
  ["Epic 04 · Outcome pricing", "https://drive.google.com/drive/folders/1H0c0xzhhBFDz3hImnREyk1sjkb8atJNI", "meters and contracts — preview only"],
  ["Epic 07 · SI partner network", "https://drive.google.com/drive/folders/17mQw4M2Y0MBqFVQlzVKYzC3FtUlCVZh9", "lighthouse and sandbox — preview only"],
  ["Epic 08 · Review labor", "https://drive.google.com/drive/folders/11_9Xf4R28OJ4CK5FIvgFyyHIIHcjFnpv", "marketplace queues — not in local Studio"],
  ["Epic 09 · Redaction", "https://drive.google.com/drive/folders/1k2CcZWbgjbUdWFCx2iWy6H6Ec7mDqF5S", "module scope — preview only"],
  ["Epic 10 · Forensics bake-off", "https://drive.google.com/drive/folders/11EQD2AzYi5_NYVyJW0lVWHoYQVTjDThO", "vendor scoreboard — preview only"],
  ["Epic 06.5 · Self-serve keys", "https://drive.google.com/drive/folders/17wfumxfKANoxGAAg7X0QMLCdvvuPwuLS", "hosted playground only"],
];

const MCP_TOOL_CATALOG = [
  { id: "idp_submit_intake", summary: "POST multipart intake with Idempotency-Key" },
  { id: "idp_poll_run", summary: "GET run status, stages, and manifest pointers" },
  { id: "idp_fetch_evidence", summary: "GET digest-verified artifacts for a run_id" },
];

function roadmap2027Drawer() {
  return el("details", { class: "roadmap-drawer" },
    el("summary", {}, "2027 roadmap (parked epics — links only)"),
    el("p", { class: "hint" }, "Drive PRD story folders for contract / 2027 scope. No interactive controls in local Studio."),
    el("ul", { class: "roadmap-list" },
      PARKED_EPIC_LINKS.map(([title, href, note]) => el("li", {},
        el("a", { href, target: "_blank", rel: "noopener noreferrer" }, title),
        el("span", { class: "hint" }, " — " + note)))),
    el("p", { class: "hint" }, "Traceability: docs/drive-ux-screen-traceability.md · Full index: docs/drive-index.md · PRD screens: folder 08."));
}

function journeyWalkthroughSection() {
  const goSplit = () => { setHash("playground/split"); showProcessorWorkspace("split").catch(fail); };
  const goExtract = () => { setHash("playground/extract"); showProcessorWorkspace("extract").catch(fail); };
  return section("Guided journeys (A–E)",
    el("p", { class: "hint" }, "docs/iron-mountain-idp-user-journeys.md — same run_id threads Process → Jobs → Review → Integrate."),
    el("ul", { class: "journey-list" },
      el("li", {}, el("strong", {}, "A"), " · First five minutes: Process → sample → Jobs → Integrate ",
        el("button", { type: "button", onclick: () => open("Process") }, "Start")),
      el("li", {}, el("strong", {}, "B"), " · Own file intake (no type picker) — use Run intake on Process"),
      el("li", {}, el("strong", {}, "C"), " · Split mixed_lc packet ",
        el("button", { type: "button", onclick: goSplit }, "Open Split lab")),
      el("li", {}, el("strong", {}, "D"), " · Unknown type → Review queue ",
        el("button", { type: "button", onclick: () => open("Review") }, "Open queue")),
      el("li", {}, el("strong", {}, "E"), " · Invoice extract fixture ",
        el("button", { type: "button", onclick: goExtract }, "Open Extract lab"))));
}

function epic02RouterOverview(runId, decisions) {
  const used = new Set((decisions || []).map((d) => String(d.tier ?? "")));
  const pill = (label, on) => el("span", { class: "chip " + (on ? "teal" : "neutral") }, label);
  const rows = decisions || [];
  return section("Epic 02 · Router overview",
    el("p", { class: "hint" }, "Story 2.1 · Routing tiers used on this run (read-only). Changes require a pinned release in Govern."),
    el("p", {}, pill("Deterministic (0)", used.has("0")), " ", pill("Structured (1)", used.has("1")), " ", pill("Vision (2)", used.has("2")),
      " ", el("button", { type: "button", onclick: () => open("Govern") }, "Govern gates")),
    rows.length ? table([
      { label: "Field", key: "field_id" },
      { label: "Profile", key: "model_profile" },
      { label: "Tier", render: (r) => String(r.tier ?? "") },
      { label: "Attempt", render: (r) => String(r.attempt ?? "") },
      { label: "Reason", key: "reason_code" },
    ], rows) : el("p", { class: "hint" }, "No per-element routing recorded on this manifest."));
}

function mcpToolsSection() {
  return section("Epic 06.2 · MCP tools (reference)",
    el("p", { class: "hint" }, "Three-tool surface from Drive Story 6.2. MCP server is not hosted in local Studio — use REST via Integrate."),
    table([
      { label: "Tool", key: "id" },
      { label: "Intent", key: "summary" },
    ], MCP_TOOL_CATALOG));
}

function reasonCountChips(row) {
  const counts = row.reason_counts || {};
  const keys = Object.keys(counts);
  if (!keys.length) return el("span", { class: "hint" }, "—");
  return el("span", {}, keys.map((key) => chip(key + " ×" + counts[key], "reason")));
}

function table(columns, rows, onClick) {
  const head = el("tr", {}, columns.map((c) => el("th", {}, c.label)));
  const body = rows.map((row) => el("tr", onClick ? { class: "click", onclick: () => onClick(row) } : {},
    columns.map((c) => el("td", {}, c.render ? c.render(row) : row[c.key]))));
  return el("table", {}, el("thead", {}, head), el("tbody", {}, body));
}

function section(title, ...content) { return el("section", {}, el("h2", {}, title), ...content); }
function fail(error) { view.prepend(el("p", { class: "error", role: "alert" }, error.message)); }
function setNotice(node, message, isError) {
  node.className = isError ? "error" : "hint";
  if (isError) node.setAttribute("role", "alert");
  else node.removeAttribute("role");
  node.textContent = message || "";
}
function stopPolling() { if (timer) { clearInterval(timer); timer = null; } }
const tile = (label, value, note) => el("div", { class: "tile" }, el("div", { class: "tile-value" }, value), el("div", { class: "tile-label" }, label), note ? el("small", {}, note) : null);

const LENSES = ["parse", "classify", "split", "extract"];
const PROCESSOR_DEFAULT_SAMPLE = {
  parse: "parse_simple_invoice",
  classify: "parse_simple_invoice",
  split: "mixed_lc",
  extract: "commercial_invoice",
};
const TAB_HASH = {
  Process: "process",
  Playground: "playground",
  Jobs: "jobs",
  Types: "types",
  Packets: "packets",
  Review: "review",
  Evaluate: "evaluate",
  Govern: "govern",
  Integrate: "integrate",
};

const TABS = {
  Process: showProcess,
  Playground: showPlaygroundHub,
  Jobs: showAllRuns,
  Types: showRegistry,
  Packets: showPackets,
  Review: showReviewQueue,
  Evaluate: showEvaluations,
  Govern: showGovern,
  Integrate: showIntegrate,
};

let ignoreNextHash = false;

function setHash(path) {
  const next = path.startsWith("/") ? path.slice(1) : path;
  const current = (location.hash || "").replace(/^#\/?/, "");
  if (current !== next) {
    ignoreNextHash = true;
    location.hash = next;
  }
}

function parseHash() {
  const raw = (location.hash || "#/process").replace(/^#\/?/, "");
  const q = raw.indexOf("?");
  const path = q >= 0 ? raw.slice(0, q) : raw;
  const parts = path.split("/").filter(Boolean);
  const params = new URLSearchParams(q >= 0 ? raw.slice(q + 1) : "");
  const lensParam = params.get("lens");
  let lens = "parse";
  if (lensParam && LENSES.includes(lensParam)) lens = lensParam;
  else if (parts[0] !== "jobs" || parts.length < 2) {
    const stored = sessionStorage.getItem("idp-session-lens");
    if (stored && LENSES.includes(stored)) lens = stored;
  }
  return { path, parts, lens };
}

function renderTabs(active) {
  tabs.replaceChildren(...Object.keys(TABS).map((name) =>
    el("button", { class: name === active ? "active" : "", onclick: () => open(name) }, name)));
}

async function open(name, updateHash = true) {
  stopPolling();
  renderTabs(name);
  view.replaceChildren(el("p", {}, "Loading…"));
  if (updateHash && TAB_HASH[name]) setHash(TAB_HASH[name]);
  try { await TABS[name](); } catch (error) { view.replaceChildren(); fail(error); }
}

async function routeFromHash() {
  if (!token()) return;
  const { parts, lens } = parseHash();
  const head = parts[0] || "process";
  if (head === "jobs" && parts[1]) {
    await showRun(parts[1], lens);
    return;
  }
  if (head === "playground" && parts[1] && LENSES.includes(parts[1])) {
    await showProcessorWorkspace(parts[1]);
    return;
  }
  if (head === "playground") {
    await showPlaygroundHub();
    return;
  }
  if (head === "types") {
    if (parts[1] === "rulebooks") {
      const ref = parts[2] && parts[3] ? parts[2] + "/" + parts[3] : "";
      await showRuleCatalogs(ref);
    } else if (parts[1] === "package" && parts[2] && parts[3]) {
      await showIdpPackage(parts[2], parts[3]);
    } else {
      await showRegistry(parts[1] || "");
    }
    return;
  }
  const tabByPath = {
    process: "Process",
    jobs: "Jobs",
    types: "Types",
    integrate: "Integrate",
    packets: "Packets",
    review: "Review",
    evaluate: "Evaluate",
    govern: "Govern",
  };
  const tab = tabByPath[head] || "Process";
  await open(tab, false);
}

// ---------------------------------------------------------------- queue landing (items 7, 9)
const OPEN_STATES = ["PENDING", "RUNNING", "PARKED", "WAITING_REVIEW"];
const REVIEW_STATES = ["PARKED", "WAITING_REVIEW"];

function duration(ms) {
  const minutes = Math.max(0, Math.round(ms / 60000));
  return minutes < 60 ? minutes + " min" : Math.floor(minutes / 60) + " h " + (minutes % 60) + " min";
}

function elapsedLabel(row) {
  const start = Date.parse(row.created_at);
  const end = Date.parse(row.updated_at);
  if (!Number.isFinite(start) || !Number.isFinite(end)) return "—";
  const sec = Math.max(0, Math.round((end - start) / 1000));
  if (sec < 60) return sec + "s";
  return Math.floor(sec / 60) + "m " + (sec % 60) + "s";
}

function statusChip(status) {
  const kind = REVIEW_STATES.includes(status) ? "amber" : status === "FAILED" ? "red" : status === "COMPLETED" ? "teal" : "neutral";
  return chip(status, kind);
}

function copyText(text, notice) {
  navigator.clipboard.writeText(text).then(() => { if (notice) notice.textContent = "Copied."; }).catch(() => {
    if (notice) notice.textContent = "Copy failed; select the snippet manually.";
  });
}

function originBase() {
  return window.location.origin || "http://127.0.0.1:8000";
}

function medianReviewMs(runs) {
  const times = runs.filter((r) => r.status === "COMPLETED").map((r) => Date.parse(r.updated_at) - Date.parse(r.created_at))
    .filter((t) => Number.isFinite(t) && t >= 0).sort((a, b) => a - b);
  if (!times.length) return null;
  return times[Math.floor(times.length / 2)];
}

function kpis(runs) {
  const today = new Date().toDateString();
  const open = runs.filter((r) => OPEN_STATES.includes(r.status));
  const oldest = open.length ? Math.min(...open.map((r) => Date.parse(r.created_at))) : null;
  const median = medianReviewMs(runs);
  return el("div", { class: "tiles" },
    tile("Open", open.length),
    tile("Resolved today", runs.filter((r) => r.status === "COMPLETED" && new Date(r.updated_at).toDateString() === today).length),
    tile("Median review time", median === null ? "—" : duration(median), "from completed runs on this tenant"),
    tile("Needing review", runs.filter((r) => REVIEW_STATES.includes(r.status)).length),
    tile("SLA at risk", "not configured", "Epic 01.4 — no SLA target in local Studio"));
}

function uploadCard(contract) {
  const sector = el("select", { name: "sector_id" }, contract.sectors.map((s) => el("option", { value: s.sector_id }, s.sector_id)));
  const type = el("select", { name: "document_type_id" });
  const version = el("select", { name: "type_version" });
  const file = el("input", { type: "file", name: "file" });
  const status = el("p", { class: "hint", id: "upload-status" });
  const fillTypes = () => {
    const current = contract.sectors.find((s) => s.sector_id === sector.value);
    type.replaceChildren(...current.document_types.map((t) => el("option", { value: t.document_type_id }, t.document_type_id)));
    fillVersions();
  };
  const fillVersions = () => {
    const current = contract.sectors.find((s) => s.sector_id === sector.value).document_types.find((t) => t.document_type_id === type.value);
    version.replaceChildren(...current.versions.map((v) => el("option", { value: v }, v)));
  };
  sector.addEventListener("change", fillTypes);
  type.addEventListener("change", fillVersions);
  fillTypes();
  const limitMb = Math.round(contract.max_upload_bytes / 1048576);
  const drop = el("div", { class: "drop", tabindex: "0" },
    "Click or drop PDF, PNG, JPEG, TIFF, or parse JSON",
    el("div", { class: "hint" }, "Automatic intake — no sector/type picker on this path"));
  const show = () => {
    if (file.files.length) setNotice(status, file.files[0].name + " (" + file.files[0].size + " bytes)", false);
    else setNotice(status, "", false);
  };
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => {
    e.preventDefault(); drop.classList.remove("over");
    if (e.dataTransfer.files.length) { file.files = e.dataTransfer.files; show(); }
  });
  drop.addEventListener("click", () => file.click());
  file.addEventListener("change", show);
  const fixtureOverride = el("input", { type: "checkbox", id: "fixture-override", name: "fixture_override" });
  const form = el("form", { id: "upload", onsubmit: (event) => { event.preventDefault(); void submitUpload(event); } },
    el("details", {}, el("summary", {}, "Fixture routing (developer override)"),
      el("label", {}, fixtureOverride, " Force sector / document type / version (skips automatic classify)"),
      el("label", {}, "Sector ", sector), el("label", {}, "Document type ", type), el("label", {}, "Version ", version)),
    drop, el("label", {}, "File ", file), el("button", { type: "submit", class: "run-primary" }, "Run intake"));
  return section("1 · Document", form, status,
    el("p", { class: "hint" }, "Accepted: " + contract.accepted_media_types.join(", ") + ". Maximum " + limitMb + " MB. "
      + contract.tier + " Local-first processing; data stays on this machine."));
}

async function showReviewQueue() {
  renderTabs("Review");
  const runs = await json("/v1/playground/runs");
  const needs = runs.filter((r) => REVIEW_STATES.includes(r.status));
  const queueTable = needs.length ? table([
    { label: "Run", render: (r) => short(r.run_id) },
    { label: "Status", render: (r) => statusChip(r.status) },
    { label: "Type", render: (r) => r.sector_id + "/" + r.document_type_id },
    { label: "Wait", render: (r) => elapsedLabel(r) },
    { label: "Reasons", render: (r) => reasonCountChips(r) },
    { label: "Open", render: (r) => el("button", { type: "button", onclick: () => showRun(r.run_id, "extract") }, "Open workspace") },
  ], needs) : el("p", {}, "No runs waiting for review.");
  view.replaceChildren(
    studioWarnBanner(),
    section("Epic 01 · Review queue", el("p", { class: "hint" }, "Story 1.1 queue entry · 1.2 reason chips on rows · 1.4–1.5 KPI strip — open Extract lens for evidence beside fields."),
      kpis(runs), queueTable),
    roadmap2027Drawer());
}

let quickRunBusy = false;

async function submitQuickRun(sampleId, status, lens, trigger) {
  if (!sampleId) {
    if (status) setNotice(status, "No sample is wired for this processor.", true);
    return;
  }
  if (quickRunBusy) {
    if (status) setNotice(status, "A sample is already submitting…", false);
    return;
  }
  if (!(await mintDevTokenIfEnabled()) && !requirePlaygroundToken(status)) return;
  const restore = [];
  const markBusy = (btn, label) => {
    if (!btn) return;
    restore.push([btn, btn.disabled, btn.textContent]);
    btn.disabled = true;
    btn.textContent = label;
  };
  quickRunBusy = true;
  markBusy(trigger, "Running…");
  view.querySelectorAll("button").forEach((btn) => {
    if (btn.textContent.trim() === "Run" || btn.textContent.trim() === "Try sample") markBusy(btn, "Running…");
  });
  try {
    if (status) setNotice(status, "Submitting " + sampleId + " (parse can take several seconds)…", false);
    const response = await api("/v1/playground/quick-run", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey() },
      body: JSON.stringify({ sample_id: sampleId }),
    });
    const result = await response.json();
    if (!result.run_id) throw new Error("Server response missing run_id");
    if (result.intake) sessionStorage.setItem("idp-last-intake", JSON.stringify(result.intake));
    sessionStorage.setItem("idp-session-sample", sampleId);
    sessionStorage.setItem("idp-session-run", result.run_id);
    if (lens) sessionStorage.setItem("idp-session-lens", lens);
    if (status) setNotice(status, "Queued " + sampleId + " · opening job " + short(result.run_id), false);
    const activeLens = lens || sessionStorage.getItem("idp-session-lens") || "parse";
    await showRun(result.run_id, activeLens);
  } catch (error) {
    if (status) setNotice(status, error.message, true);
    else fail(error);
    restore.forEach(([btn, disabled, text]) => { btn.disabled = disabled; btn.textContent = text; });
  } finally {
    quickRunBusy = false;
  }
}

function howItWorksStrip() {
  const steps = ["Parse artifact", "Classify against taxonomy", "Split pages", "Pin harness", "Extract or review"];
  return section("How it works", el("ol", { class: "stagebar" },
    steps.map((label) => el("li", { class: "stage-step neutral" }, el("strong", {}, label)))));
}

function processorTitle(processor) {
  return processor.charAt(0).toUpperCase() + processor.slice(1);
}

function playgroundProcessorCards() {
  const openWs = (processor) => {
    setHash("playground/" + processor);
    showProcessorWorkspace(processor).catch(fail);
  };
  return section("2 · Playground processors",
    el("p", { class: "hint" }, "Epic 6.4 · Test one processor; the same run is a Job."),
    el("div", { class: "try-grid" }, LENSES.map((processor) => el("div", { class: "try-card" },
      el("h3", {}, processorTitle(processor)),
      el("p", {}, "Workspace for ", processor, " results on a governed run."),
      el("button", { type: "button", onclick: () => openWs(processor) }, "Open workspace")))));
}

function tryLocalCards(samples) {
  const status = el("p", { class: "hint" });
  const byId = Object.fromEntries((samples || []).map((s) => [s.id, s]));
  const card = (title, body, actionLabel, onclick) => el("div", { class: "try-card" },
    el("h3", {}, title), el("p", {}, body),
    el("button", { type: "button", onclick }, actionLabel));
  const invoice = byId.commercial_invoice;
  const mixed = byId.mixed_lc;
  return section("Shortcuts",
    el("p", { class: "hint" }, "One governed pipeline — these jump to common fixtures without leaving the product."),
    el("div", { class: "try-grid" },
      card("Run intake", "Drop a PDF or image below. No sector or type picker on the default path.", "Try it", () => {
        const drop = document.querySelector(".drop");
        if (drop) drop.scrollIntoView({ behavior: "smooth" });
        setNotice(status, "Use the upload dropzone below.", false);
      }),
      invoice ? card("Invoice fixture", invoice.label, "Try extract sample", (ev) => submitQuickRun(invoice.id, status, "extract", ev.currentTarget).catch((e) => { setNotice(status, e.message, true); })) : null,
      mixed ? card("Mixed packet", mixed.label, "Try split sample", (ev) => submitQuickRun(mixed.id, status, "split", ev.currentTarget).catch((e) => { setNotice(status, e.message, true); })) : null,
      card("Browse types", "Registered types, harnesses, and model profiles (read-only).", "Open Types", () => open("Types")),
    ),
    status);
}

function quickRunPanel(samples) {
  if (!samples || !samples.length) return null;
  const status = el("p", { class: "hint" });
  const row = el("div", { class: "tiles" }, samples.map((sample) => el("button", {
    type: "button",
    onclick: (ev) => submitQuickRun(sample.id, status, null, ev.currentTarget).catch((e) => { setNotice(status, e.message, true); }),
  }, sample.label)));
  return section("Quick test samples", el("p", { class: "hint" }, "One-click governed runs using pinned fixtures (no pipeline editing)."), row, status);
}

function apiSnippets(kind, runId, sampleId) {
  const base = originBase();
  const tokenPh = "<token>";
  const keyPh = "<idempotency-key>";
  const rid = runId || "<run_id>";
  const sid = sampleId || sessionStorage.getItem("idp-session-sample") || "commercial_invoice";
  const curlIntake = "curl -X POST " + base + "/v1/intake \\\n  -H \"Authorization: Bearer " + tokenPh + "\" \\\n  -H \"Idempotency-Key: " + keyPh + "\" \\\n  -F file=@document.pdf";
  const curlQuick = "curl -X POST " + base + "/v1/playground/quick-run \\\n  -H \"Authorization: Bearer " + tokenPh + "\" \\\n  -H \"Idempotency-Key: " + keyPh + "\" \\\n  -H \"Content-Type: application/json\" \\\n  -d '{\"sample_id\":\"" + sid + "\"}'";
  const curlPoll = "curl -X GET " + base + "/v1/playground/runs/" + rid + " \\\n  -H \"Authorization: Bearer " + tokenPh + "\"";
  const pyPoll = "import time, requests\nbase = " + JSON.stringify(base) + "\nheaders = {\"Authorization\": \"Bearer " + tokenPh + "\"}\nrun_id = " + JSON.stringify(rid) + "\nwhile True:\n    r = requests.get(base + \"/v1/playground/runs/\" + run_id, headers=headers)\n    r.raise_for_status()\n    status = r.json()[\"run\"][\"status\"]\n    print(status)\n    if status not in (\"PENDING\", \"RUNNING\"):\n        break\n    time.sleep(1)";
  const jsPoll = "const base = " + JSON.stringify(base) + ";\nconst headers = { Authorization: \"Bearer " + tokenPh + "\" };\nconst runId = " + JSON.stringify(rid) + ";\nasync function poll() {\n  for (;;) {\n    const r = await fetch(base + \"/v1/playground/runs/\" + runId, { headers });\n    const body = await r.json();\n    const status = body.run.status;\n    if (![\"PENDING\", \"RUNNING\"].includes(status)) return body;\n    await new Promise((ok) => setTimeout(ok, 1000));\n  }\n}";
  const pySubmit = kind === "quick"
    ? "import requests, uuid\nbase = " + JSON.stringify(base) + "\nheaders = {\"Authorization\": \"Bearer " + tokenPh + "\", \"Idempotency-Key\": str(uuid.uuid4())}\nr = requests.post(base + \"/v1/playground/quick-run\", headers=headers, json={\"sample_id\": \"" + sid + "\"})\nprint(r.json()[\"run_id\"])"
    : "import requests, uuid\nbase = " + JSON.stringify(base) + "\nheaders = {\"Authorization\": \"Bearer " + tokenPh + "\", \"Idempotency-Key\": str(uuid.uuid4())}\nfiles = {\"file\": open(\"document.pdf\", \"rb\")}\nr = requests.post(base + \"/v1/intake\", headers=headers, files=files)\nprint(r.json()[\"run_id\"])";
  const jsSubmit = kind === "quick"
    ? "const headers = { Authorization: \"Bearer " + tokenPh + "\", \"Content-Type\": \"application/json\", \"Idempotency-Key\": crypto.randomUUID() };\nconst r = await fetch(" + JSON.stringify(base + "/v1/playground/quick-run") + ", { method: \"POST\", headers, body: JSON.stringify({ sample_id: \"" + sid + "\" }) });\nconsole.log((await r.json()).run_id);"
    : "const body = new FormData();\nbody.append(\"file\", fileInput.files[0]);\nconst r = await fetch(" + JSON.stringify(base + "/v1/intake") + ", { method: \"POST\", headers: { Authorization: \"Bearer " + tokenPh + "\", \"Idempotency-Key\": crypto.randomUUID() }, body });\nconsole.log((await r.json()).run_id);";
  return {
    curl: { submit: kind === "poll" ? curlPoll : (kind === "quick" ? curlQuick : curlIntake), poll: curlPoll },
    python: { submit: kind === "poll" ? pyPoll : pySubmit, poll: pyPoll },
    javascript: { submit: kind === "poll" ? jsPoll : jsSubmit, poll: jsPoll },
  };
}

function openApiIntegration(kind, runId, sampleId) {
  document.getElementById("api-overlay")?.remove();
  let lang = "curl";
  const notice = el("p", { class: "hint" });
  const submitPre = el("pre", {});
  const pollPre = el("pre", {});
  const sidOrDefault = () => sampleId || sessionStorage.getItem("idp-session-sample") || "commercial_invoice";
  const context = kind === "quick" ? ("Fixture " + sidOrDefault()) : kind === "poll" ? "This run" : "Automatic intake";
  const paint = () => {
    const snip = apiSnippets(kind, runId, sidOrDefault());
    submitPre.textContent = snip[lang].submit;
    pollPre.textContent = snip[lang].poll;
  };
  const langBtn = (id, label) => el("button", { type: "button", class: "lang-btn", onclick: () => { lang = id; paint(); } }, label);
  const overlay = el("div", { id: "api-overlay", class: "modal-backdrop", onclick: (e) => { if (e.target === overlay) overlay.remove(); } },
    el("div", { class: "modal", role: "dialog", "aria-labelledby": "api-title" },
      el("div", { class: "modal-head" },
        el("h2", { id: "api-title" }, "API Integration"),
        el("span", { class: "chip teal" }, context),
        el("button", { type: "button", onclick: () => overlay.remove() }, "Close")),
      el("p", { class: "hint" }, "Bearer JWT on this origin. Replace <token> with the token stored for this tab. New submits need a new Idempotency-Key."),
      el("div", { class: "lang-tabs" }, langBtn("curl", "cURL"), langBtn("python", "Python"), langBtn("javascript", "JavaScript")),
      el("h3", {}, "1. Submit"),
      el("button", { type: "button", onclick: () => copyText(submitPre.textContent, notice) }, "Copy"),
      submitPre,
      el("h3", {}, "2. Poll until terminal status"),
      el("button", { type: "button", onclick: () => copyText(pollPre.textContent, notice) }, "Copy"),
      pollPre,
      el("p", { class: "hint" }, "Terminal: COMPLETED, WAITING_REVIEW, PARKED, or FAILED. Fan-out parents list child run ids; poll each."),
      notice));
  document.body.append(overlay);
  paint();
}

function workspaceDropzone(onFile) {
  const file = el("input", { type: "file", name: "file" });
  const status = el("p", { class: "hint" });
  const drop = el("div", { class: "drop", tabindex: "0" }, "Drop a document here or choose a file");
  const show = () => {
    if (file.files.length) {
      setNotice(status, file.files[0].name + " (" + file.files[0].size + " bytes)", false);
      sessionStorage.setItem("idp-session-file", file.files[0].name);
    } else setNotice(status, "", false);
    onFile(file.files[0] || null);
  };
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => {
    e.preventDefault(); drop.classList.remove("over");
    if (e.dataTransfer.files.length) { file.files = e.dataTransfer.files; show(); }
  });
  file.addEventListener("change", show);
  drop.addEventListener("click", () => file.click());
  return el("div", {}, drop, el("label", {}, "File ", file), status);
}

function processorConfigPanel(processor, contract) {
  const hints = {
    parse: "Accepted: " + contract.accepted_media_types.join(", ") + ". Sandboxed parser; source SHA-256 once known.",
    classify: "marker-rules/2 · MIN_EVIDENCE=2 · disposition KNOWN vs review.",
    split: "Original 1-based pages; fan-out when two or more extractable segments.",
    extract: "Pinned sector/type/version from harness; routing tiers are policy, not controls here.",
  };
  return section("Configuration (read-only)", el("p", { class: "hint" }, hints[processor] || ""));
}

async function showPlaygroundHub() {
  renderTabs("Playground");
  view.replaceChildren(
    el("p", { class: "hint" }, "Test one processor. The same run is a Job."),
    playgroundProcessorCards(),
  );
}

async function showProcessorWorkspace(processor) {
  if (!LENSES.includes(processor)) {
    await showPlaygroundHub();
    return;
  }
  renderTabs("Playground");
  sessionStorage.setItem("idp-session-lens", processor);
  const contract = await json("/v1/playground/contract");
  const samples = (contract.quick_samples || []).filter((s) => {
    if (s.processor === processor) return true;
    if (processor === "classify" && s.processor === "parse") return true;
    return false;
  });
  const defaultId = PROCESSOR_DEFAULT_SAMPLE[processor] || (samples[0] && samples[0].id);
  const status = el("p", { class: "hint" });
  const result = el("div", { class: "pane" }, el("p", { class: "hint" }, "Result appears after Run sample or Try sample."));
  let pendingFile = null;
  const drop = workspaceDropzone((file) => { pendingFile = file; });
  const runFile = async (trigger) => {
    if (!pendingFile) {
      if (defaultId) {
        await submitQuickRun(defaultId, status, processor, trigger);
        return;
      }
      if (!(await mintDevTokenIfEnabled()) && !requirePlaygroundToken(status)) return;
      setNotice(status, "Choose a PDF or image on the dropzone first, or use Run sample under Samples.", true);
      const zone = view.querySelector(".drop");
      if (zone) zone.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    if (!(await mintDevTokenIfEnabled()) && !requirePlaygroundToken(status)) return;
    setNotice(status, "Submitting " + pendingFile.name + "…", false);
    const body = new FormData();
    body.append("file", pendingFile);
    const response = await api("/v1/intake", { method: "POST", body, headers: { "Idempotency-Key": idempotencyKey() } });
    const intake = await response.json();
    if (intake.intake) sessionStorage.setItem("idp-last-intake", JSON.stringify(intake.intake));
    sessionStorage.setItem("idp-session-run", intake.run_id);
    await showRun(intake.run_id, processor);
  };
  view.replaceChildren(
    el("p", { class: "breadcrumb" }, "Playground / ", processorTitle(processor)),
    el("p", {},
      el("button", { type: "button", onclick: (ev) => submitQuickRun(defaultId, status, processor, ev.currentTarget).catch((e) => { setNotice(status, e.message, true); }) }, "Try sample"),
      " ",
      el("button", { type: "button", onclick: (ev) => runFile(ev.currentTarget).catch((e) => { setNotice(status, e.message, true); }) }, "Run file"),
      " ",
      el("button", { type: "button", onclick: () => openApiIntegration(processor === "extract" ? "quick" : "intake", null, defaultId) }, "API Integration"),
      " ",
      el("button", { type: "button", onclick: () => open("Jobs") }, "Open in Jobs")),
    status,
    el("div", { class: "studio-three" },
      el("div", { class: "pane" }, drop),
      el("div", { class: "pane" },
        processorConfigPanel(processor, contract),
        samples.length ? section("Samples", el("p", { class: "hint" }, "Each Run sample submits a pinned fixture. Parse can take several seconds."), el("ul", {}, samples.map((s) => el("li", {},
          s.label, " ",
          el("button", {
            type: "button",
            class: "sample-run",
            onclick: (ev) => submitQuickRun(s.id, status, processor, ev.currentTarget).catch((e) => { setNotice(status, e.message, true); }),
          }, "Run sample"))))) : el("p", { class: "hint" }, "No built-in samples for this processor.")),
      el("div", { class: "pane" }, result)),
  );
}

const PACKET_RULEBOOK_HINT = {
  "trade_finance/letter_of_credit": { sector_id: "trade_finance", rulebook_id: "ucp_isbp_lc_v1" },
};

function typesSubnav(active) {
  return el("p", { class: "hint" },
    el("button", { type: "button", class: active === "types" ? "active-tab" : "", onclick: () => open("Types") }, "Document types"),
    " · ",
    el("button", { type: "button", class: active === "rulebooks" ? "active-tab" : "", onclick: () => setHash("types/rulebooks") }, "Rule catalogs"),
    " · ",
    el("button", { type: "button", class: active === "package" ? "active-tab" : "", onclick: () => setHash("types/package/trade_finance/trade_finance_idp") }, "TF IDP package"));
}

async function showIdpPackage(sectorId, packageId) {
  renderTabs("Types");
  const data = await json("/v1/playground/idp-packages/" + encodeURIComponent(sectorId) + "/" + encodeURIComponent(packageId));
  const pkg = data.package;
  const families = Object.entries(pkg.document_types_by_family || {}).map(([family, types]) => section(family + " (" + types.length + ")",
    table([
      { label: "Type", key: "type_id" },
      { label: "Name", key: "display_name" },
      { label: "Extract", render: (r) => (r.extraction ? chip("modeled", "teal") : chip("recognized", "amber")) },
    ], types)));
  view.replaceChildren(typesSubnav("package"),
    section(pkg.display_name,
      el("p", {}, pkg.summary),
      el("p", {}, pkg.document_type_count + " document types · ", pkg.modeled_document_type_count, " modeled · digest ", short(data.digest)),
      el("details", {}, el("summary", {}, "Check types (UCP / ISBP)"), el("pre", {}, pretty(pkg.check_types))),
      el("details", {}, el("summary", {}, "Packet products"), el("pre", {}, pretty(pkg.packet_types))),
      el("details", {}, el("summary", {}, "Rulebooks"), el("pre", {}, pretty(pkg.rulebooks)))),
    section("Document types by family", families));
}

async function showRuleCatalogs(rulebookRef) {
  renderTabs("Types");
  const listing = await json("/v1/playground/rule-catalogs");
  const rows = listing.rule_catalogs || [];
  const holder = el("div");
  const renderList = () => {
    holder.replaceChildren(table([
      { label: "Sector", key: "sector_id" },
      { label: "Rulebook", key: "rulebook_id" },
      { label: "Name", key: "display_name" },
      { label: "Rules", render: (r) => r.executable_rule_count + " / " + r.rule_count + " executable" },
      { label: "Digest", render: (r) => short(r.digest) },
      { label: "Open", render: (r) => el("button", {
        type: "button",
        onclick: () => setHash("types/rulebooks/" + r.sector_id + "/" + r.rulebook_id),
      }, "Open") },
    ], rows));
  };
  const renderDetail = async (sectorId, rulebookId) => {
    const data = await json("/v1/playground/rule-catalogs/" + encodeURIComponent(sectorId) + "/" + encodeURIComponent(rulebookId));
    const catalog = data.catalog;
    const rules = (catalog.rules || []).map((rule) => el("div", { class: "card" },
      el("strong", {}, rule.rule_id, rule.executable === false ? chip("deferred", "amber") : chip("executable", "teal")),
      el("p", {}, rule.title || ""),
      rule.standard_refs && rule.standard_refs.length ? el("p", { class: "hint" }, rule.standard_refs.map((ref) => ref.corpus_id + " " + (ref.cite || "")).join(" · ")) : null,
      rule.deferred_reason ? el("p", {}, rule.deferred_reason) : null,
      el("pre", {}, pretty(rule.check))));
    holder.replaceChildren(
      el("button", { type: "button", onclick: () => { setHash("types/rulebooks"); renderList(); } }, "← All rule catalogs"),
      section(catalog.display_name,
        el("p", {}, catalog.sector_id + "/" + catalog.rulebook_id + " v" + catalog.version + " · digest ", short(data.digest)),
        el("p", {}, catalog.summary || ""),
        el("p", { class: "hint" }, "Cross-document checks produce review candidates only — same discrepancy engine as LC packets."),
        (catalog.standards || []).length ? el("details", {}, el("summary", {}, "Referenced standards"), el("pre", {}, pretty(catalog.standards))) : null),
      section("Rules", rules));
  };
  view.replaceChildren(typesSubnav("rulebooks"),
    section("Epic 12 · Rule catalogs", el("p", { class: "hint" }, "Story 12.1 · Browse compiled rulebooks; rule compile harness is future — cross-doc checks use executable rules only."),
      el("p", { class: "hint" }, "Selectable rulebooks per sector (UCP/ISBP for trade finance, coding guides for healthcare). Packet manifests pin which rules run."),
      holder));
  if (rulebookRef && rulebookRef.includes("/")) {
    const [sectorId, rulebookId] = rulebookRef.split("/", 2);
    await renderDetail(sectorId, rulebookId);
  } else {
    renderList();
  }
}

async function showRegistry(typeId) {
  renderTabs("Types");
  const registry = await json("/v1/playground/registry");
  const familyFilter = el("select", {}, el("option", { value: "" }, "All families"),
    ...[...new Set(registry.types.map((t) => t.family || "other"))].sort().map((f) => el("option", { value: f }, f)));
  const holder = el("div");
  const render = async (typeId) => {
    if (!typeId) {
      holder.replaceChildren(table([
        { label: "Type", key: "type_id" },
        { label: "Name", key: "display_name" },
        { label: "Status", render: (r) => chip(r.status, r.status === "modeled" ? "teal" : "amber") },
        { label: "Family", key: "family" },
        { label: "Extract", render: (r) => (r.extraction_supported ? "yes" : "review/onboard") },
        { label: "Markers", render: (r) => String(r.marker_count) },
        { label: "Harness", render: (r) => (r.harnesses.length ? r.harnesses.map((h) => h.version).join(", ") : "—") },
        { label: "Detail", render: (r) => el("button", { onclick: () => render(r.type_id) }, "Open") },
      ], registry.types.filter((row) => !familyFilter.value || row.family === familyFilter.value)));
      return;
    }
    const detail = await json("/v1/playground/registry/" + encodeURIComponent(typeId));
    const harnessBlocks = detail.harnesses.map((h) => el("div", { class: "card" },
      el("strong", {}, h.sector_id + "/" + h.document_type_id + " " + h.version),
      el("p", {}, "Harness ", h.harness_id || "n/a", " · digest ", short(h.type_digest)),
      h.skill_summary ? el("pre", {}, h.skill_summary) : null,
      el("p", {}, "Fields: ", (h.fields || []).map((f) => f.field_id).join(", ") || "none"),
      el("pre", {}, pretty(h.allowed_model_profiles_by_element || {})),
      h.routing_profile ? el("p", {}, "Routing baseline tier ", String(h.routing_profile.baseline_tier),
        " · budget ", String(h.routing_profile.max_document_budget_units)) : null));
    holder.replaceChildren(
      el("button", { onclick: () => render("") }, "← All types"),
      section(detail.profile.display_name + " (" + typeId + ")",
        el("p", {}, chip(detail.profile.status), " family ", detail.profile.family || "—"),
        el("details", {}, el("summary", {}, "Classification markers (" + detail.profile.markers.length + ")"),
          el("pre", {}, detail.profile.markers.join("\n") || "none"))),
      harnessBlocks.length ? section("Harness packs", harnessBlocks) : el("p", {}, "No executable harness registered."),
    );
  };
  familyFilter.addEventListener("change", () => render(""));
  view.replaceChildren(typesSubnav("types"),
    section("Taxonomy", el("p", {}, registry.type_count + " types · " + registry.modeled_count + " modeled extraction packs"),
      el("p", { class: "hint" }, "Read-only registry: taxonomy from document_types.py, harnesses from domains/."),
      el("label", {}, "Family ", familyFilter)),
    registry.runtime_models ? section("Local model routing",
      el("pre", {}, pretty(registry.runtime_models))) : null,
    section("Model tiers", el("pre", {}, pretty(registry.tier_catalog))),
    holder,
  );
  await render(typeId || "");
}

async function showGovern() {
  await showPromotion();
}

async function showIntegrate() {
  renderTabs("Integrate");
  const patterns = {
    upload: { method: "POST", path: "/v1/intake", headers: ["Authorization: Bearer …", "Idempotency-Key: …"], body: "multipart file" },
    poll: { method: "GET", path: "/v1/runs/{run_id}" },
    events: { method: "GET", path: "/v1/runs/{run_id}/events" },
    evidence: { method: "GET", path: "/v1/playground/runs/{run_id}" },
    review: { method: "POST", path: "/v1/packages/{run_id}/review-decision", note: "human or authorized agent only" },
  };
  view.replaceChildren(studioWarnBanner(),
    el("p", { class: "hint" }, "Journey A · After your first run, copy poll + artifacts recipes here (Bearer only)."),
    mcpToolsSection(),
    section("Rule catalogs", el("p", { class: "hint" }, "Sector rulebooks for cross-document discrepancy checks (UCP/ISBP, clinical scrub, …)."),
      el("button", { type: "button", onclick: () => setHash("types/rulebooks") }, "Browse rule catalogs"),
      el("p", {}, "API: GET /v1/playground/rule-catalogs · POST /v1/packets/{packet_id}/comparisons after assembly.")),
    section("Processor recipes", el("p", { class: "hint" }, "Bearer JWT on this origin. Read-only polling plus explicit review mutations."),
      el("div", { class: "try-grid" },
        LENSES.map((processor) => el("div", { class: "try-card" },
          el("h3", {}, processorTitle(processor)),
          el("button", {
            type: "button",
            onclick: () => openApiIntegration(processor === "extract" ? "quick" : "intake", null, PROCESSOR_DEFAULT_SAMPLE[processor]),
          }, "API snippets")))),
      el("p", {},
        el("button", { type: "button", onclick: () => openApiIntegration("intake") }, "Automatic intake"), " ",
        el("button", { type: "button", onclick: () => openApiIntegration("quick", null, "commercial_invoice") }, "Extract fixture")),
      el("pre", {}, pretty(patterns))),
    section("Immutable learning", el("p", {}, "Candidates and patterns are DRAFT-only until held-out evaluation and approval."),
      el("button", { onclick: () => open("Govern") }, "Open govern tab")),
    roadmap2027Drawer(),
  );
}

function segmentCards(data) {
  const segments = data.detected_segments || [];
  if (!segments.length) return el("p", { class: "hint" }, "No page-bounded document candidates recorded yet.");
  const childIds = (data.segment_fanout && data.segment_fanout.child_run_ids) || [];
  return el("div", { class: "cards" }, segments.map((segment, index) => {
    const pages = Array.isArray(segment.pages) ? segment.pages : [];
    const pageLabel = pages.length ? "p" + pages.join("–p") : "pages unknown";
    const dtype = segment.document_type_id || "unknown";
    const review = dtype === "unknown" || !segment.document_type_id;
    const child = childIds[index];
    return el("div", { class: "card segment-card" + (review ? " review" : "") },
      pageLabel, " · ", dtype,
      child ? el("div", {}, el("button", { type: "button", onclick: () => showRun(child) }, "Open child " + short(child))) : null,
      review ? chip("review required", "amber") : chip("routed", "teal"));
  }));
}

function intakeBanner(intake) {
  if (!intake) return null;
  const lines = [el("strong", {}, "Automatic intake")];
  if (intake.execution_plan === "segment_fanout") {
    lines.push(" · ", chip("segment fan-out", "teal"), " → anticipated ", intake.anticipated_acceptance_state || "SEGMENT_FAN_OUT");
    if (intake.proposed_segments && intake.proposed_segments.length) {
      lines.push(el("ul", { class: "timeline" }, intake.proposed_segments.map((s) =>
        el("li", {}, "p", (s.pages || []).join("–"), " · ", s.document_type_id || "?"))));
    }
  } else if (intake.execution_plan === "review_required") {
    lines.push(" · ", chip("Non-Identified stack", "amber"), " · ", intake.document_type_id || "unclassified");
  } else {
    lines.push(" · ", chip(intake.document_type_id || "classified", "teal"));
  }
  return el("div", { class: "intake-banner" }, ...lines);
}

function lanePane(data) {
  const stages = el("ul", { class: "timeline" }, (data.stage_records || []).map((row) =>
    el("li", {}, el("strong", {}, row.stage), " · ", chip(row.disposition || "recorded"),
      row.document_type_id ? " · " + row.document_type_id : "",
      row.reason_code ? " (" + row.reason_code + ")" : "")));
  const packetList = (data.packets || []).length ? el("ul", { class: "timeline" },
    data.packets.map((p) => el("li", {}, short(p.packet_id), " ", p.document_type_id, " ", chip(p.status)))) : el("p", { class: "hint" }, "Not linked to a packet.");
  const fanout = data.segment_fanout && data.segment_fanout.packet_id
    ? el("p", { class: "hint" }, "LC packet ", short(data.segment_fanout.packet_id), " · ", childIdsText(data.segment_fanout.child_run_ids))
    : null;
  return el("div", {},
    el("h3", {}, "Detected documents"), segmentCards(data), fanout,
    el("h3", {}, "Pipeline"), stageBar(data.stages),
    el("h4", {}, "Stage records"), stages,
    el("h4", {}, "Packets"), packetList);
}

function childIdsText(ids) {
  return (ids || []).length ? ids.length + " child run(s)" : "none";
}

function runsTable(rows, onClick) {
  return table([
    { label: "Run", render: (r) => short(r.run_id) },
    { label: "Status", render: (r) => statusChip(r.status) },
    { label: "Type", render: (r) => r.sector_id + "/" + r.document_type_id },
    { label: "Duration", render: (r) => elapsedLabel(r) },
    { label: "Updated", key: "updated_at" },
  ], rows, onClick);
}

function lensSwitcher(runId, activeLens, onPick) {
  return el("div", { class: "pagenav lens-bar" }, LENSES.map((lens) => el("button", {
    type: "button",
    class: lens === activeLens ? "active" : "",
    onclick: () => {
      sessionStorage.setItem("idp-session-lens", lens);
      setHash("jobs/" + runId + "?lens=" + lens);
      onPick(lens);
    },
  }, processorTitle(lens))));
}

function lensFocusNote(lens) {
  const notes = {
    parse: "Parse JSON and page structure.",
    classify: "Stage records and disposition.",
    split: "Detected segments and fan-out children.",
    extract: "Fields, routing, and review.",
  };
  return el("p", { class: "hint" }, "Lens: ", chip(processorTitle(lens), "teal"), " — ", notes[lens] || "");
}

const documentUi = {};

function sourceDocumentPane(runId, data) {
  const source = (data.artifacts || []).find((a) => a.role === "source");
  const ui = (documentUi[runId] = documentUi[runId] || { page: 1, maxPage: 1 });
  const stage = el("div", { class: "stage" });
  const canvas = el("canvas", { class: "overlay" });
  const pageLabel = el("span", {});
  const pageNote = el("p", { class: "hint" });
  const ctx = { image: null, pageW: 0, pageH: 0, pdfFailed: false };
  const redrawOverlay = () => {
    const image = ctx.image;
    if (!image || !image.clientWidth) return;
    canvas.width = image.clientWidth;
    canvas.height = image.clientHeight;
    const scale = image.clientWidth / ctx.pageW;
    const g = canvas.getContext("2d");
    g.clearRect(0, 0, canvas.width, canvas.height);
    g.font = "bold 13px system-ui";
    for (const hl of manifestFieldHighlights(data, ui.page)) {
      const color = hl.flag ? "#B7791F" : "#0E9B8B";
      const b = hl.bbox;
      g.strokeStyle = color;
      g.lineWidth = hl.flag ? 3 : 2;
      g.strokeRect(b[0] * scale, b[1] * scale, (b[2] - b[0]) * scale, (b[3] - b[1]) * scale);
      g.fillStyle = color;
      g.fillText(hl.label, b[0] * scale + 2, Math.max(12, b[1] * scale - 3));
    }
  };
  const parseArt = (data.artifacts || []).find((a) => a.role === "parse");
  const isImage = !!(source && source.media_type.startsWith("image/"));
  const isPdf = !!(source && source.media_type === "application/pdf");

  const renderNav = () => {
    pageLabel.textContent = "Page " + ui.page + " of " + ui.maxPage;
    const viewable = isImage ? ui.page === 1 : (isPdf && !ctx.pdfFailed);
    pageNote.textContent = viewable ? "" : (source
      ? (isImage ? "Single image source; page 1 only." : (isPdf ? "PDF page could not be rendered." : "Preview not available for this media type."))
      : "No source artifact on this run.");
  };

  if (parseArt) {
    api(artifactUrl(runId, parseArt.artifact_id)).then((r) => r.json()).then((body) => {
      ui.maxPage = Math.max(1, (body.pages || []).length);
      renderNav();
    }).catch(() => {});
  }

  let pdfRequest = 0;
  const loadPdfPage = () => {
    const ticket = ++pdfRequest;
    api("/v1/playground/runs/" + runId + "/pages/" + ui.page + "/image").then(async (r) => {
      if (!r.ok) throw new Error("render " + r.status);
      const blob = await r.blob();
      if (ticket !== pdfRequest) return;
      const width = parseFloat(r.headers.get("X-Page-Width"));
      const height = parseFloat(r.headers.get("X-Page-Height"));
      if (!(width > 0 && height > 0)) throw new Error("render size");
      const image = el("img", { alt: "Source page " + ui.page, src: URL.createObjectURL(blob) });
      image.addEventListener("load", () => {
        ctx.image = image; ctx.pageW = width; ctx.pageH = height; ctx.pdfFailed = false; redrawOverlay();
      });
      stage.replaceChildren(image, canvas);
      ctx.pdfFailed = false;
      renderNav();
    }).catch(() => {
      if (ticket === pdfRequest) { ctx.pdfFailed = true; ctx.image = null; stage.replaceChildren(canvas); renderNav(); }
    });
  };

  const nav = el("div", { class: "pagenav" },
    el("button", { type: "button", onclick: () => { ui.page = Math.max(1, ui.page - 1); renderNav(); if (isPdf) loadPdfPage(); } }, "Previous page"),
    pageLabel,
    el("button", { type: "button", onclick: () => { ui.page = Math.min(ui.maxPage, ui.page + 1); renderNav(); if (isPdf) loadPdfPage(); } }, "Next page"));

  if (!source) return section("Source document", el("p", { class: "hint" }, "No source artifact on this run."));
  if (isImage) {
    api(artifactUrl(runId, source.artifact_id)).then((r) => r.blob()).then((blob) => {
      const image = el("img", { alt: "Source", src: URL.createObjectURL(blob) });
      image.addEventListener("load", () => {
        ctx.image = image; ctx.pageW = image.naturalWidth; ctx.pageH = image.naturalHeight; redrawOverlay();
      });
      stage.append(image, canvas);
    }).catch((e) => { pageNote.textContent = e.message; });
  } else if (isPdf) {
    loadPdfPage();
  } else {
    pageNote.textContent = "Preview not available for " + source.media_type + ".";
  }
  renderNav();
  return section("Source document", el("p", { class: "hint" }, "Epic 6.4 · Teal outlines show source regions; amber marks missing-evidence fields."),
    nav, el("div", { class: "docwrap" }, stage), pageNote);
}

function runWorkspace(runId, data, lens) {
  let active = "workspace";
  const host = el("div", {});
  const tabRow = el("div", { class: "canvas-tabs" });
  const names = { workspace: "Workspace", config: "Configuration", result: "Result", timeline: "Timeline", api: "API" };
  const redraw = () => {
    if (active === "workspace") {
      if (lens === "extract") {
        host.replaceChildren(el("div", { class: "drive-grid drive-run-canvas" },
          el("div", { class: "drive-col" }, sourceDocumentPane(runId, data)),
          el("div", { class: "drive-col" },
            section("Epic 6.4 · Extracted fields", extractionFieldsTable(data),
              el("p", { class: "hint" }, "Review state comes from occurrences and missing-evidence rules — not marketing labels.")),
            reviewPanel(runId, data))));
      } else if (lens === "parse") {
        host.replaceChildren(el("div", { class: "studio-three" },
          el("div", { class: "pane" }, sourceDocumentPane(runId, data)),
          el("div", { class: "pane" }, lanePane(data)),
          el("div", { class: "pane" }, resultsPane(runId, data, "parse"))));
      } else if (lens === "classify") {
        host.replaceChildren(el("div", { class: "studio-three" },
          el("div", { class: "pane" }, sourceDocumentPane(runId, data)),
          el("div", { class: "pane" }, lanePane(data)),
          el("div", { class: "pane" }, onboardingLoopPane(data), segmentCards(data))));
      } else {
        host.replaceChildren(el("div", { class: "studio-three" },
          el("div", { class: "pane" }, sourceDocumentPane(runId, data)),
          el("div", { class: "pane" }, segmentCards(data), lanePane(data)),
          el("div", { class: "pane" }, el("p", { class: "hint" }, "Child runs open from segment cards."))));
      }
      return;
    }
    if (active === "api") {
      host.replaceChildren(el("div", { class: "pane full-pane" },
        el("p", {}, el("button", { type: "button", onclick: () => openApiIntegration("poll", runId) }, "Open API Integration")),
        el("pre", {}, pretty({
          submit: "POST /v1/intake",
          poll: "GET /v1/playground/runs/" + runId,
          artifacts: "GET /v1/playground/runs/" + runId + "/artifacts/{id}",
        }))));
      return;
    }
    host.replaceChildren(
      el("div", { class: "studio-three" },
        active === "config" ? el("div", { class: "pane full-pane" },
          routingTierStrip(data.routing_decisions),
          epic05ProvenanceSection(data.artifacts, data.pins),
          routingSection(data.routing_decisions)) : null,
        active === "result" ? el("div", { class: "pane full-pane" }, resultsPane(runId, data)) : null,
        active === "timeline" ? el("div", { class: "pane full-pane" }, el("pre", {}, pretty(data.events || []))) : null,
      ),
    );
  };
  const tabButtons = {};
  Object.keys(names).forEach((key) => {
    const btn = el("button", {
      type: "button",
      class: key === active ? "sel" : "",
      onclick: () => {
        active = key;
        Object.entries(tabButtons).forEach(([k, b]) => { b.className = k === active ? "sel" : ""; });
        redraw();
      },
    }, names[key]);
    tabButtons[key] = btn;
    tabRow.append(btn);
  });
  redraw();
  return el("div", {}, lensFocusNote(lens), tabRow, host);
}

function routingTierStrip(decisions) {
  const used = new Set((decisions || []).map((d) => String(d.tier ?? "")));
  const pill = (label, on) => el("span", { class: "chip " + (on ? "teal" : "neutral") }, label);
  return section("Routing (read-only)",
    el("p", {}, pill("Deterministic", used.has("0")), " ", pill("Structured", used.has("1")), " ", pill("Vision", used.has("2"))),
    el("p", { class: "hint" }, "Selected by policy for this run. Changing a tier requires a new pinned release, not this screen."));
}

function resultsPane(runId, data, mode) {
  const manifest = data.manifest;
  const parseArt = (data.artifacts || []).find((a) => a.role === "parse");
  const summary = manifest && !manifest.error
    ? el("p", {}, "Acceptance ", chip(manifest.acceptance_state || "unknown"), "; exceptions: ", (manifest.exception_fields || []).join(", ") || "none")
    : el("p", {}, "No verified manifest yet.");
  const routeByField = Object.fromEntries((data.routing_decisions || []).map((d) => [d.field_id, d]));
  const fields = manifest && manifest.extraction ? extractionFieldsTable(data) : null;
  const parseHolder = el("pre", {}, parseArt ? "Open Parse JSON to load." : "No parse artifact on this run.");
  const loadParse = () => {
    if (!parseArt) return;
    api("/v1/playground/runs/" + runId + "/artifacts/" + parseArt.artifact_id.split("/").map(encodeURIComponent).join("/"))
      .then((r) => r.json()).then((body) => { parseHolder.textContent = pretty(body); }).catch((e) => { parseHolder.textContent = e.message; });
  };
  const effort = data.onboarding_loop && data.onboarding_loop.best_effort_extraction;
  const body = el("div", {}, summary, fields);
  const show = (next) => {
    body.replaceChildren(summary);
    if (next === "fields") {
      if (fields) body.append(fields);
      else if (effort) body.append(bestEffortExtractPane(effort));
      else body.append(el("p", {}, "No extraction yet."));
    }
    if (next === "parse") { body.append(parseHolder); loadParse(); }
    if (next === "manifest") body.append(el("pre", {}, manifest ? pretty(manifest) : "—"));
  };
  if (mode) show(mode);
  return el("div", {},
    el("div", { class: "pagenav" },
      el("button", { type: "button", onclick: () => show("fields") }, "Fields"),
      el("button", { type: "button", onclick: () => show("parse") }, "Parse JSON"),
      el("button", { type: "button", onclick: () => show("manifest") }, "Manifest")),
    body);
}

async function showLedger() {
  renderTabs("Govern");
  const rows = await json("/v1/playground/improvement-ledger");
  view.replaceChildren(el("button", { onclick: () => open("Govern") }, "Back to govern"),
    section("Epic 11 · Improvement ledger", el("p", { class: "hint" }, "Story 11.2 · Append-only compounding proof (read-only)."),
    rows.length ? table([
    { label: "When", key: "created_at" },
    { label: "Kind", key: "entry_kind" },
    { label: "Aggregate", render: (r) => r.aggregate_type + " " + short(r.aggregate_id) },
    { label: "Summary", render: (r) => JSON.stringify(r.summary) },
  ], rows) : el("p", {}, "No ledger entries yet.")));
}

function routingSection(decisions) {
  if (!decisions || !decisions.length) return section("Model routing", el("p", { class: "hint" }, "No per-element routing decisions on this manifest."));
  return section("Model routing", table([
    { label: "Field", key: "field_id" },
    { label: "Profile", key: "model_profile" },
    { label: "Tier", render: (r) => String(r.tier ?? "") },
    { label: "Attempt", render: (r) => String(r.attempt ?? "") },
    { label: "Reason", key: "reason_code" },
  ], decisions));
}

function onboardingLoopPane(data) {
  const loop = data.onboarding_loop || {};
  const proposal = loop.proposal;
  const effort = loop.best_effort_extraction;
  if (!proposal && !effort) {
    return el("p", { class: "hint" }, "Trade Finance identification did not match. No Non-Identified stack recorded yet.");
  }
  const items = [
    el("p", {}, chip("Non-Identified IDP", "amber"),
      loop.human_registered ? chip("tenant type created", "teal") : chip("awaiting confirmation", "amber"),
      loop.auto_registered ? chip("auto-registered", "red") : chip("not auto-registered", "teal")),
  ];
  const typeInput = el("input", { class: "onboard-input-sm", value: (proposal && (proposal.proposed_type_id || "")) || "" });
  const nameInput = el("input", { class: "onboard-input-sm", value: (proposal && (proposal.proposed_display_name || "")) || "" });
  if (proposal) {
    items.push(
      el("p", {}, "Inferred type"),
      el("p", {}, el("label", {}, "Type id ", typeInput)),
      el("p", {}, el("label", {}, "Display name ", nameInput)),
      el("p", { class: "hint" }, "Markers: ", (proposal.suggested_markers || []).join(" · ") || "none"),
      el("p", { class: "hint" }, "Salient terms: ", (proposal.salient_terms || []).join(", ") || "none"),
    );
  }
  const fieldRows = [];
  const proposed = (effort && effort.proposed_fields) || [];
  proposed.forEach((field) => {
    const keep = el("input", { type: "checkbox", checked: "checked" });
    const label = el("input", { value: field.label || field.field_id || "" });
    const defn = el("input", { class: "onboard-input-md", value: field.definition || "" });
    const id = el("input", { value: field.field_id || "" });
    fieldRows.push({ keep, id, label, defn, valueType: field.value_type || "string", sample: field.value || "" });
  });
  const tableHost = el("div");
  const renderFields = () => {
    tableHost.replaceChildren(proposed.length || fieldRows.length ? table([
      { label: "Keep", render: (r) => r.keep },
      { label: "Field id", render: (r) => r.id },
      { label: "Label", render: (r) => r.label },
      { label: "Definition", render: (r) => r.defn },
    ], fieldRows) : el("p", { class: "hint" }, "No proposed fields. Add one below or approve as classify-only."));
  };
  renderFields();
  const addId = el("input", { placeholder: "field_id" });
  const addLabel = el("input", { placeholder: "Label" });
  const addDef = el("input", { class: "onboard-input-md", placeholder: "Definition" });
  const addBtn = el("button", { type: "button", onclick: () => {
    const keep = el("input", { type: "checkbox", checked: "checked" });
    const id = el("input", { value: addId.value || "" });
    const label = el("input", { value: addLabel.value || "" });
    const defn = el("input", { value: addDef.value || "" });
    fieldRows.push({ keep, id, label, defn, valueType: "string", sample: "" });
    renderFields();
  } }, "Add field");
  if (effort) items.push(bestEffortExtractPane(effort), el("p", {}, "Confirm fields to extract on later documents"), tableHost,
    el("p", {}, addId, " ", addLabel, " ", addDef, " ", addBtn));
  const note = el("p", { class: "hint" });
  if (!loop.human_registered && data.run && data.run.status === "WAITING_REVIEW") {
    items.push(
      el("button", { type: "button", onclick: async () => {
        try {
          const fields = fieldRows.filter((r) => r.keep.checked).map((r) => ({
            field_id: r.id.value, label: r.label.value, definition: r.defn.value || r.label.value,
            value_type: r.valueType || "string", sample_value: r.sample || "",
          }));
          await api("/v1/playground/runs/" + data.run.run_id + "/onboarding/decision", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              action: "approve",
              type_id: typeInput.value,
              display_name: nameInput.value,
              sector_id: "general",
              markers: (proposal && proposal.suggested_markers) || [],
              fields,
            }),
          });
          note.textContent = "Tenant document type created. Later uploads of this type will classify here.";
          showRun(data.run.run_id, "classify");
        } catch (err) {
          note.textContent = err.message;
        }
      } }, "Create document type"),
      el("button", { type: "button", onclick: async () => {
        try {
          await api("/v1/playground/runs/" + data.run.run_id + "/onboarding/decision", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ action: "reject" }),
          });
          showRun(data.run.run_id, "classify");
        } catch (err) {
          note.textContent = err.message;
        }
      } }, "Dismiss"),
      note,
    );
  } else if (loop.human_registered) {
    items.push(el("p", { class: "hint" }, "Confirmed tenant type: ", (loop.decision && loop.decision.type_id) || ""));
  }
  return section("Onboarding loop", ...items);
}

function bestEffortExtractPane(effort) {
  const preview = (effort.reading_order_text || "").slice(0, 1200);
  const fields = effort.proposed_fields || [];
  return el("div", { class: "card" },
    el("strong", {}, "Best-effort extraction"),
    el("p", {}, chip(effort.acceptance_state || "REVIEW_REQUIRED", "amber"),
      " · source ", effort.field_proposal_source || "none",
      " · pages ", String(effort.page_count ?? "—"),
      " · elements ", String(effort.element_count ?? "—")),
    fields.length ? el("ul", {}, ...fields.slice(0, 12).map((f) => el("li", {}, (f.label || f.field_id) + ": " + (f.value || "")))) : null,
    preview ? el("pre", {}, preview) : el("p", {}, "No reading-order text."));
}

function packageResumePanel(runId, status, currentNode) {
  if (currentNode === "classify_split") return el("p", { class: "hint" }, "This run is parked for type onboarding. Use Create document type on the Classify lens instead of graph resume.");
  if (!["PARKED", "WAITING_REVIEW"].includes(status)) return null;
  const note = el("p", { class: "hint" });
  return section("Package review gate",
    el("p", {}, "Package-level review is required before the graph can resume."),
    el("button", { onclick: async () => {
      try {
        const decisionId = (crypto.randomUUID && crypto.randomUUID()) || String(Date.now());
        await api("/v1/packages/" + runId + "/review-decision", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            decision_id: decisionId,
            action: "ACCEPT_EXCEPTIONS",
            decided_at: new Date().toISOString(),
            rationale_code: "playground_resume",
          }),
        });
        note.textContent = "Resume queued; worker will continue the same checkpoint thread.";
        await showRun(runId);
      } catch (e) { fail(e); }
    } }, "Accept exceptions and queue resume"), note);
}

async function showProcess() {
  renderTabs("Process");
  const [runs, contract] = await Promise.all([json("/v1/playground/runs"), json("/v1/playground/contract")]);
  const sorted = runs.slice().sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at));
  const recent = sorted.slice(0, 8);
  const needs = sorted.filter((r) => REVIEW_STATES.includes(r.status));
  const left = el("div", { class: "drive-col" },
    uploadCard(contract),
    tryLocalCards(contract.quick_samples),
    playgroundProcessorCards());
  const right = el("div", { class: "drive-col" },
    section("Result & activity", kpis(runs),
      el("p", {}, el("button", { type: "button", onclick: () => openApiIntegration("intake") }, "API Integration"),
        " ",
        el("button", { type: "button", onclick: () => open("Jobs") }, "View all jobs")),
      el("h3", {}, "Needs attention"),
      needs.length ? runsTable(needs, (r) => showRun(r.run_id)) : el("p", { class: "hint" }, "No runs waiting for review."),
      el("h3", {}, "Recent runs"),
      recent.length ? runsTable(recent, (r) => showRun(r.run_id)) : el("p", { class: "hint" }, "No runs yet. Upload a document to start.")));
  view.replaceChildren(
    studioWarnBanner(),
    journeyWalkthroughSection(),
    howItWorksStrip(),
    el("div", { class: "drive-grid" }, left, right),
    section("Activity log", sorted.length ? runsTable(sorted.slice(0, 12), (r) => showRun(r.run_id)) : el("p", {}, "No runs yet.")),
    roadmap2027Drawer());
}

async function showAllRuns() {
  renderTabs("Jobs");
  const runs = await json("/v1/playground/runs");
  const query = el("input", { type: "search", placeholder: "Search run id or type", "aria-label": "Search runs" });
  const filter = el("select", { "aria-label": "Status filter" },
    el("option", { value: "all" }, "All"),
    el("option", { value: "open" }, "In progress"),
    el("option", { value: "completed" }, "Completed"),
    el("option", { value: "failed" }, "Failed"),
    el("option", { value: "review" }, "Needs review"));
  const holder = el("div");
  const paint = () => {
    const q = query.value.trim().toLowerCase();
    const f = filter.value;
    const rows = runs.filter((r) => {
      if (f === "open" && !OPEN_STATES.includes(r.status)) return false;
      if (f === "completed" && r.status !== "COMPLETED") return false;
      if (f === "failed" && r.status !== "FAILED") return false;
      if (f === "review" && !REVIEW_STATES.includes(r.status)) return false;
      if (!q) return true;
      return String(r.run_id).toLowerCase().includes(q) || String(r.document_type_id || "").toLowerCase().includes(q);
    });
    holder.replaceChildren(rows.length ? table([
      { label: "Run", render: (r) => short(r.run_id) },
      { label: "Status", render: (r) => statusChip(r.status) },
      { label: "Type", render: (r) => r.sector_id + "/" + r.document_type_id },
      { label: "Duration", render: (r) => elapsedLabel(r) },
      { label: "Created", key: "created_at" },
      { label: "Open", render: (r) => el("button", { type: "button", onclick: () => showRun(r.run_id) }, "Open") },
    ], rows) : el("p", {}, "No matching runs."));
  };
  query.addEventListener("input", paint);
  filter.addEventListener("change", paint);
  paint();
  view.replaceChildren(section("Jobs", el("p", { class: "hint" }, "Durable job console for this tenant."), el("div", { class: "pagenav" }, filter, query), holder));
}

async function submitUpload(event) {
  const formEl = event.currentTarget || event.target;
  const fileInput = formEl.querySelector('input[type="file"]');
  const notice = document.getElementById("upload-status");
  const submitBtn = formEl.querySelector('button[type="submit"]');
  const restoreBtn = () => {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "Run intake";
    }
  };
  if (!requirePlaygroundToken(notice)) {
    if (notice) notice.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return;
  }
  if (!fileInput || !fileInput.files.length) {
    if (notice) setNotice(notice, "Choose a PDF or image on the dropzone first, then click Run intake.", true);
    const zone = formEl.querySelector(".drop");
    if (zone) zone.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  const fileName = fileInput.files[0].name;
  const body = new FormData();
  body.append("file", fileInput.files[0]);
  const useFixture = formEl.querySelector("#fixture-override")?.checked;
  if (useFixture) {
    body.append("sector_id", formEl.querySelector('select')?.value || "trade_finance");
    const selects = formEl.querySelectorAll("select");
    if (selects[1]) body.append("document_type_id", selects[1].value);
    if (selects[2]) body.append("type_version", selects[2].value);
  }
  try {
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Submitting…";
    }
    if (notice) setNotice(notice, "Submitting " + fileName + "…", false);
    const response = await api(useFixture ? "/v1/packages" : "/v1/intake", {
      method: "POST", body, headers: { "Idempotency-Key": idempotencyKey() },
    });
    const result = await response.json();
    if (!result.run_id) throw new Error("Server response missing run_id");
    if (result.intake) sessionStorage.setItem("idp-last-intake", JSON.stringify(result.intake));
    sessionStorage.setItem("idp-session-run", result.run_id);
    const lens = sessionStorage.getItem("idp-session-lens") || "parse";
    if (notice) setNotice(notice, "Run queued (" + short(result.run_id) + "). Opening job…", false);
    await showRun(result.run_id, lens);
  } catch (error) {
    if (notice) {
      setNotice(notice, error.message, true);
      notice.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } else fail(error);
  } finally {
    restoreBtn();
  }
}

// ---------------------------------------------------------------- run page
const STAGE_CLASS = { "not executed": "neutral", recorded: "teal", KNOWN: "teal", complete: "teal", "in progress": "amber" };

function stageBar(stages) {
  return el("ol", { class: "stagebar" }, (stages || []).map((s) => el("li", { class: "stage-step " + (STAGE_CLASS[s.state] || "amber") },
    el("strong", {}, s.stage), el("span", {}, s.state), s.detail ? el("small", {}, s.detail) : null)));
}

function provenanceChain(artifacts) {
  const order = ["source", "parse", "manifest"];
  const byRole = Object.fromEntries((artifacts || []).map((a) => [a.role, a]));
  const steps = order.filter((role) => byRole[role]).map((role) => {
    const a = byRole[role];
    return el("li", {},
      el("strong", {}, role), " → ",
      el("code", {}, short(a.artifact_id)), " · digest ", el("code", {}, short(a.sha256)));
  });
  if (!steps.length) return el("p", { class: "hint" }, "No digest-verified artifact chain on this run yet.");
  return el("div", {},
    el("ol", { class: "provenance-chain" }, steps),
    el("p", { class: "hint" }, "Epic 6.4 · Retention verification IDs come from ops retention policies (admin API) — not configured in this UI."));
}

function epic05ProvenanceSection(artifacts, pins) {
  return section("Epic 05 · Provenance & pins",
    el("p", { class: "hint" }, "Story 5.2 · Source → parse → manifest chain; immutable pins from the manifest."),
    el("h4", {}, "Artifact chain"), provenanceChain(artifacts),
    el("h4", {}, "Pinned components"), pinsTable(pins));
}

// Pins table: component, version, digest. Anything without a digest is flagged "unpinnable".
function pinsTable(pins) {
  const rows = [];
  const isDigest = (key) => /digest|sha/i.test(key);
  for (const [key, value] of Object.entries(pins)) {
    if (Array.isArray(value)) {
      for (const item of value) {
        rows.push({ component: item.element_kind || item.name || item.skill_id || key, version: item.version, digest: item.digest || item.sha256 });
      }
    } else if (value && typeof value === "object") {
      rows.push({ component: key, version: value.version, digest: value.digest });
    } else if (isDigest(key)) {
      rows.push({ component: key.replace(/_?digest$/i, "") || key, version: null, digest: value, merge: true });
    } else {
      rows.push({ component: key, version: value, digest: null, versionOnly: true });
    }
  }
  const flag = (value) => (value ? el("code", {}, value) : chip("unpinnable", "amber"));
  return table([
    { label: "Component", key: "component" },
    { label: "Version", render: (r) => (r.version === null || r.version === undefined ? (r.merge ? "-" : chip("unpinnable", "amber")) : String(r.version)) },
    { label: "Digest", render: (r) => (r.versionOnly ? "-" : flag(r.digest)) },
  ], rows);
}

const reviewUi = {}; // per-run UI state that survives redraws: selected field, page, last receipt

function resolveRunLens(runId, lens) {
  if (lens && LENSES.includes(lens)) return lens;
  const hash = parseHash();
  if (hash.parts[0] === "jobs" && hash.parts[1] === String(runId)) return hash.lens;
  const stored = sessionStorage.getItem("idp-session-lens");
  return stored && LENSES.includes(stored) ? stored : "parse";
}

async function showRun(runId, lens) {
  stopPolling();
  const activeLens = resolveRunLens(runId, lens);
  sessionStorage.setItem("idp-session-lens", activeLens);
  sessionStorage.setItem("idp-session-run", runId);
  setHash("jobs/" + runId + "?lens=" + activeLens);
  renderTabs("Jobs");
  let currentLens = activeLens;
  const draw = async () => {
    const data = await json("/v1/playground/runs/" + runId);
    let intakeMeta = null;
    try {
      const raw = sessionStorage.getItem("idp-last-intake");
      if (raw) intakeMeta = JSON.parse(raw);
    } catch (e) { /* ignore */ }
    const copyNote = el("span", { class: "hint" });
    const typeLabel = (data.run.sector_id && data.run.document_type_id)
      ? data.run.sector_id + "/" + data.run.document_type_id
      : "Classifying…";
    const switchLens = (next) => { currentLens = next; draw().catch(fail); };
    view.replaceChildren(
      ...[
        el("p", { class: "breadcrumb" }, "Jobs / ", short(data.run.run_id), " / ", typeLabel),
        lensSwitcher(runId, currentLens, switchLens),
        el("p", {},
          el("button", { onclick: () => open("Process") }, "Back to Process"), " ",
          el("button", { type: "button", onclick: () => open("Jobs") }, "All jobs"), " ",
          el("button", { type: "button", onclick: () => copyText(String(data.run.run_id), copyNote) }, "Copy run id"), " ",
          el("button", { type: "button", onclick: () => openApiIntegration("poll", data.run.run_id) }, "API Integration"),
          " ", copyNote),
        intakeBanner(intakeMeta),
        section("Run " + data.run.run_id,
          el("p", {}, "Status: ", statusChip(data.run.status), " at node ", data.run.current_node || "-"),
          data.run.status === "PENDING"
            ? el("p", { class: "hint" }, "Queued. Start the local worker if this stays PENDING (uv run idp worker).")
            : data.run.status === "RUNNING"
              ? el("p", { class: "hint" }, "Worker is running this job…")
              : null,
          stageBar(data.stages)),
        packageResumePanel(runId, data.run.status, data.run.current_node),
      epic05ProvenanceSection(data.artifacts, data.pins),
      epic02RouterOverview(runId, data.routing_decisions),
      section("Run canvas", runWorkspace(runId, data, currentLens)),
      section("Artifacts", artifactList(runId, data.artifacts)),
      section("Packets", packetLinks(runId, data)),
        section("Events", table([
          { label: "#", key: "event_id" }, { label: "Type", key: "event_type" }, { label: "At", key: "occurred_at" },
          { label: "Payload", render: (e) => JSON.stringify(e.payload) },
        ], data.events)),
      ].filter(Boolean),
    );
    return data.run.status;
  };
  try {
    const status = await draw();
    if (["PENDING", "RUNNING"].includes(status)) {
      timer = setInterval(async () => {
        try { if (!["PENDING", "RUNNING"].includes(await draw())) stopPolling(); } catch (e) { stopPolling(); }
      }, 3000);
    }
  } catch (error) { fail(error); }
}

function packetLinks(runId, data) {
  if (!(data.packets || []).length) return el("p", {}, "Not part of a packet.");
  const output = el("div", {});
  return el("div", {}, table([
    { label: "Packet", render: (p) => short(p.packet_id) }, { label: "Document type", key: "document_type_id" }, { label: "Status", key: "status" },
    { label: "Open", render: (p) => el("button", { onclick: () => showPacket(p.packet_id) }, "Open packet") },
    { label: "Stages", render: (p) => el("button", { onclick: () => runStages(p, output) }, "Run classifier/splitter") },
  ], data.packets), output,
  el("p", { class: "hint" }, "Stage execution appends advisory records only; it never accepts a document or applies a split."));
}

async function runStages(packet, output) {
  try {
    const response = await api("/v1/playground/packets/" + packet.packet_id + "/documents/" + packet.packet_document_id + "/stage-execution", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const result = await response.json();
    output.replaceChildren(el("p", {}, "Classification: ", chip(result.classification.disposition, result.classification.disposition === "KNOWN" ? "teal" : "amber"),
      " ", result.classification.document_type_id || "", result.classification.reason_code ? " (" + result.classification.reason_code + ")" : "",
      "; split confirmed: ", String(result.segmentation_confirmed), "; acceptance effect: ", result.acceptance_effect));
  } catch (error) { output.replaceChildren(el("p", { class: "error" }, error.message)); }
}

function artifactList(runId, artifacts) {
  const holder = el("div", { class: "viewer" });
  const list = el("ul", {}, artifacts.map((a) => el("li", {},
    el("code", {}, a.role + ": " + a.artifact_id), " ", el("small", {}, a.media_type + " sha256 " + short(a.sha256) + "…"), " ",
    el("button", { onclick: () => preview(runId, a, holder) }, "View"))));
  return el("div", {}, list, holder);
}

const artifactUrl = (runId, id) => "/v1/playground/runs/" + runId + "/artifacts/" + id.split("/").map(encodeURIComponent).join("/");

async function preview(runId, artifact, holder) {
  holder.replaceChildren(el("p", {}, "Loading artifact…"));
  try {
    const response = await api(artifactUrl(runId, artifact.artifact_id));
    const type = response.headers.get("content-type") || "";
    const blob = await response.blob();
    if (type.startsWith("image/")) holder.replaceChildren(el("img", { src: URL.createObjectURL(blob), alt: artifact.artifact_id }));
    else if (type === "application/pdf") holder.replaceChildren(el("iframe", { src: URL.createObjectURL(blob), title: artifact.artifact_id }));
    else holder.replaceChildren(el("pre", {}, type === "application/json" ? pretty(JSON.parse(await blob.text())) : "Binary artifact (" + blob.size + " bytes)"));
  } catch (error) { holder.replaceChildren(el("p", { class: "error" }, error.message)); }
}

// ---------------------------------------------------------------- review workspace (items 2-6, 8, 11)
const ACTIONS = ["ACCEPT", "CORRECT", "MISSING", "AMBIGUOUS", "UNSUPPORTED", "ESCALATE"];
const EXCEPTION_ACTIONS = ["MISSING", "AMBIGUOUS", "UNSUPPORTED", "ESCALATE"];

const latestDecision = (o) => (o.decisions.length ? o.decisions[o.decisions.length - 1] : null);
const confidenceOf = (o) => {
  const region = (o.evidence_regions || []).find((r) => r && r.confidence !== undefined);
  return region ? region.confidence : null;
};

function fieldDisplayValue(val) {
  if (val === null || val === undefined) return "null";
  if (typeof val !== "object") return textOf(val);
  if (val.normalized_value !== undefined) return textOf(val.normalized_value);
  if (val.value !== undefined) return textOf(val.value);
  return pretty(val);
}

function fieldConfidence(val) {
  if (!val || typeof val !== "object") return null;
  if (val.confidence !== undefined && val.confidence !== null) return val.confidence;
  const ev = val.evidence;
  if (ev && ev.confidence !== undefined) return ev.confidence;
  return null;
}

function reviewStateForField(data, fieldId) {
  if ((data.missing_evidence || []).includes(fieldId)) return { label: "missing evidence", cls: "abst" };
  const occ = (data.field_occurrences || []).find((o) => o.field_id === fieldId);
  if (occ) {
    const d = latestDecision(occ);
    if (!d) return { label: "pending review", cls: "pend" };
    if (EXCEPTION_ACTIONS.includes(d.action)) return { label: d.action.toLowerCase(), cls: "abst" };
    return { label: "reviewed", cls: "ok" };
  }
  const exceptions = (data.manifest && data.manifest.exception_fields) || [];
  if (exceptions.includes(fieldId)) return { label: "pending review", cls: "pend" };
  return { label: "pending review", cls: "pend" };
}

function manifestFieldHighlights(data, page) {
  const out = [];
  const ext = (data.manifest && data.manifest.extraction) || {};
  let index = 0;
  for (const [fid, val] of Object.entries(ext)) {
    const ev = val && typeof val === "object" ? val.evidence : null;
    if (ev && ev.bbox && (ev.page || 1) === page) {
      index += 1;
      out.push({ bbox: ev.bbox, label: String(index), flag: (data.missing_evidence || []).includes(fid) });
    }
  }
  return out;
}

function extractionFieldsTable(data) {
  const manifest = data.manifest;
  if (!manifest || !manifest.extraction) return el("p", { class: "hint" }, "No extraction yet.");
  const head = el("tr", {}, ["Field", "Value", "Confidence", "Review state"].map((t) => el("th", {}, t)));
  const body = Object.entries(manifest.extraction).map(([fid, val]) => {
    const conf = fieldConfidence(val);
    const confCls = conf === null || conf < 0.75 ? "low" : "high";
    const rs = reviewStateForField(data, fid);
    return el("tr", {},
      el("td", {}, el("b", {}, fid)),
      el("td", {}, fieldDisplayValue(val)),
      el("td", { class: "conf " + confCls }, textOf(conf)),
      el("td", {}, el("span", { class: "state " + rs.cls }, rs.label)));
  });
  return el("table", { class: "fields-table" }, el("thead", {}, head), el("tbody", {}, body));
}

// Decisions disagree when different reviewers' latest decisions differ in outcome or value.
function conflictOf(occurrence) {
  const latest = new Map();
  for (const d of occurrence.decisions) latest.set(d.reviewer_id, d);
  const signatures = new Set([...latest.values()].map((d) => d.action + "|" + JSON.stringify(d.corrected_value ?? null)));
  return signatures.size > 1 ? [...latest.values()] : null;
}

function stateChip(occurrence) {
  const d = latestDecision(occurrence);
  if (conflictOf(occurrence)) return chip("conflict", "red");
  if (!d) return chip("pending review", "amber");
  if (EXCEPTION_ACTIONS.includes(d.action)) return chip("exception: " + d.action.toLowerCase(), "red");
  return chip("reviewed: " + d.action.toLowerCase(), "teal");
}

function reasonDistribution(occurrences) {
  const counts = {};
  for (const o of occurrences) for (const d of o.decisions) counts[d.reason_code] = (counts[d.reason_code] || 0) + 1;
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return entries.length ? el("p", {}, "Reasons in this run: ", entries.map(([code, n]) => [chip(code + " × " + n, "reason"), " "])) : el("p", { class: "hint" }, "No decisions recorded in this run yet.");
}

function receiptPanel(occurrence, ui) {
  if (!ui.receipt) return null;
  const d = occurrence.decisions.find((x) => x.field_decision_id === ui.receipt);
  if (!d) return null;
  const box = occurrence.annotations.find((a) => a.field_decision_id === d.field_decision_id);
  const region = box ? "reviewer box p" + box.page + " " + JSON.stringify(box.bbox) : (occurrence.evidence_regions[0] ? "parser region p" + (occurrence.evidence_regions[0].page || 1) + " " + JSON.stringify(occurrence.evidence_regions[0].bbox || null) : "none");
  return el("div", { class: "receipt", role: "status" }, el("h4", {}, "Decision receipt"),
    el("dl", {}, [["Action", d.action], ["Value", d.action === "CORRECT" ? textOf(d.corrected_value) : "(unchanged)"], ["Reason", d.reason_code],
      ["Reviewer", d.reviewer_id], ["Time", d.decided_at || d.recorded_at || ""], ["Region", region], ["Runtime", "unchanged"]]
      .map(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])));
}

function reviewPanel(runId, data) {
  const occurrences = data.field_occurrences;
  const source = (data.artifacts || []).find((a) => a.role === "source");
  const ui = (reviewUi[runId] = reviewUi[runId] || { selected: null, page: 1, receipt: null, showBoxes: true });
  const root = el("div", {});
  const ctx = { image: null, drawing: false, start: null, drawn: null, drawEnabled: false };

  const seedMessage = el("p", { class: "hint" });
  const seed = el("button", { onclick: async () => {
    try {
      const result = await (await api("/v1/playground/runs/" + runId + "/occurrences", { method: "POST" })).json();
      seedMessage.textContent = result.skipped.length ? result.skipped.length + " field(s) lack evidence and are listed as missing-evidence exceptions." : "";
      await showRun(runId);
    } catch (e) { fail(e); }
  } }, "Prepare review items from manifest");

  const missing = (data.missing_evidence || []).length ? el("div", { class: "exceptions" }, el("h3", {}, "Missing evidence"),
    data.missing_evidence.map((f) => el("div", { class: "card exception" }, el("strong", {}, f), " ", chip("exception: missing evidence", "red"),
      el("p", { class: "hint" }, "No source region was recorded, so this field cannot be reviewed against the page. Escalate it outside this screen."))))
    : null;

  if (!occurrences.length) {
    root.append(...[el("p", {}, data.manifest && !data.manifest.error ? "No review items yet." : "Review items appear once the run has a verified manifest."), seed, seedMessage, missing].filter(Boolean));
    return root;
  }
  root.append(...[seed, seedMessage, reasonDistribution(occurrences), missing].filter(Boolean));

  const maxPage = Math.max(1, ...occurrences.flatMap((o) => [...(o.evidence_regions || []).map((r) => r.page || 1), ...o.annotations.map((a) => a.page)]));
  const isImage = !!(source && source.media_type.startsWith("image/"));
  const isPdf = !!(source && source.media_type === "application/pdf");
  const selected = () => occurrences.find((o) => o.occurrence_id === ui.selected) || null;

  const canvas = el("canvas", { class: "overlay" });
  const stage = el("div", { class: "stage" });
  const pageLabel = el("span", {});
  const pageNote = el("p", { class: "hint" });
  const redraw = () => {
    const image = ctx.image;
    if (!image) return;
    canvas.width = image.clientWidth; canvas.height = image.clientHeight;
    const scale = image.clientWidth / ctx.pageW;
    const g = canvas.getContext("2d");
    g.font = "bold 13px system-ui";
    const box = (b, color, width, label) => {
      g.strokeStyle = color; g.lineWidth = width;
      g.strokeRect(b[0] * scale, b[1] * scale, (b[2] - b[0]) * scale, (b[3] - b[1]) * scale);
      if (label) { g.fillStyle = color; g.fillText(label, b[0] * scale + 2, Math.max(12, b[1] * scale - 3)); }
    };
    if (ui.showBoxes !== false) occurrences.forEach((o, index) => {
      const isSel = o.occurrence_id === ui.selected;
      for (const region of o.evidence_regions || []) {
        if (region.bbox && (region.page || 1) === ui.page) box(region.bbox, isSel ? "#174A7E" : "#9aa8b8", isSel ? 3 : 1, String(index + 1));
      }
      if (isSel) for (const a of o.annotations) if (a.page === ui.page) box(a.bbox, "#0E9B8B", 2, "+");
    });
    if (ctx.drawn) box(ctx.drawn, "#B7791F", 2, null);
  };
  const toNatural = (event) => {
    const rect = canvas.getBoundingClientRect(), image = ctx.image;
    const k = ctx.pageW / rect.width;
    const clamp = (v, max) => Math.max(0, Math.min(max, v));
    return [clamp((event.clientX - rect.left) * k, ctx.pageW), clamp((event.clientY - rect.top) * k, ctx.pageH)];
  };
  canvas.addEventListener("mousedown", (e) => { if (ctx.drawEnabled && ctx.viewable) { ctx.start = toNatural(e); ctx.drawing = true; } });
  canvas.addEventListener("mousemove", (e) => {
    if (!ctx.drawing) return;
    const p = toNatural(e);
    ctx.drawn = [Math.min(ctx.start[0], p[0]), Math.min(ctx.start[1], p[1]), Math.max(ctx.start[0], p[0]), Math.max(ctx.start[1], p[1])].map(Math.round);
    redraw();
  });
  window.addEventListener("mouseup", () => { ctx.drawing = false; });

  const renderPageNav = () => {
    pageLabel.textContent = "Page " + ui.page + " of " + maxPage;
    const viewable = isImage ? ui.page === 1 : (isPdf && !ctx.pdfFailed);
    ctx.viewable = viewable;
    canvas.classList.toggle("hidden", !viewable);
    pageNote.textContent = viewable ? "" : (isImage ? "This source is a single image; only page 1 can be displayed." : (isPdf ? "This PDF page could not be rendered; evidence regions are listed on the field cards." : "Page images are not rendered for this source type; evidence regions are listed on the field cards."));
    drawBtn.disabled = !viewable;
    if (!viewable) { ctx.drawEnabled = false; ctx.drawn = null; }
    redraw();
  };
  // PDF pages are rendered server-side (sandboxed) and sized in PDF points, the unit of the parse boxes.
  let pdfRequest = 0;
  const loadPdfPage = () => {
    const ticket = ++pdfRequest;
    ctx.drawn = null;
    api("/v1/playground/runs/" + runId + "/pages/" + ui.page + "/image").then(async (r) => {
      if (!r.ok) throw new Error("render " + r.status);
      const blob = await r.blob();
      if (ticket !== pdfRequest) return;
      const width = parseFloat(r.headers.get("X-Page-Width")), height = parseFloat(r.headers.get("X-Page-Height"));
      if (!(width > 0 && height > 0)) throw new Error("render size");
      const image = el("img", { alt: "Source page " + ui.page, src: URL.createObjectURL(blob) });
      image.addEventListener("load", () => { ctx.image = image; ctx.pageW = width; ctx.pageH = height; ctx.pdfFailed = false; redraw(); });
      stage.replaceChildren(image, canvas);
      ctx.pdfFailed = false;
      renderPageNav();
    }).catch(() => { if (ticket === pdfRequest) { ctx.pdfFailed = true; ctx.image = null; stage.replaceChildren(canvas); renderPageNav(); } });
  };
  const nav = el("div", { class: "pagenav" },
    el("button", { type: "button", onclick: () => { ui.page = Math.max(1, ui.page - 1); renderPageNav(); if (isPdf) loadPdfPage(); } }, "Previous page"), pageLabel,
    el("button", { type: "button", onclick: () => { ui.page = Math.min(maxPage, ui.page + 1); renderPageNav(); if (isPdf) loadPdfPage(); } }, "Next page"),
    el("button", { type: "button", onclick: () => { ui.showBoxes = ui.showBoxes === false; redraw(); } }, "Show evidence boxes"));

  if (isImage) {
    api(artifactUrl(runId, source.artifact_id)).then((r) => r.blob()).then((blob) => {
      const image = el("img", { alt: "Source page", src: URL.createObjectURL(blob) });
      image.addEventListener("load", () => { ctx.image = image; ctx.pageW = image.naturalWidth; ctx.pageH = image.naturalHeight; redraw(); });
      stage.append(image, canvas);
    }).catch(fail);
  } else if (isPdf) {
    loadPdfPage();
  }

  // Decision form -----------------------------------------------------------
  const form = el("form", { class: "review-form" });
  const heading = el("h3", {}, "Select a field");
  const proposed = el("p", { class: "proposed" });
  const action = el("select", { name: "action" }, ACTIONS.map((a) => el("option", { value: a }, a)));
  const value = el("input", { name: "corrected_value", type: "text" });
  const reason = el("select", { name: "reason_code" });
  const suggestion = el("small", {});
  const confirm = el("input", { type: "checkbox", name: "confirm" });
  const note = el("textarea", { name: "note", maxlength: "1000", rows: "2" });
  const drawBtn = el("button", { type: "button" }, "Draw evidence box: off");
  const message = el("p", {});
  const record = el("button", { type: "submit", disabled: "" }, "Record decision");
  const reasonBlock = el("div", { class: "reason-block hidden" },
    el("p", { class: "notice" }, "A reason is required for this change."),
    el("label", {}, "Reason ", reason), suggestion, el("label", {}, confirm, " I confirm this reason code"));
  const history = el("div", {});
  const receipt = el("div", {});
  let suggested = null;

  const edited = () => {
    const o = selected();
    return !!o && (action.value !== "ACCEPT" || value.value !== textOf(o.original_value) || !!ctx.drawn);
  };
  const syncForm = () => {
    const needsReason = edited();
    reasonBlock.classList.toggle("hidden", !needsReason);
    // Plain ACCEPT is its own explicit confirmation of CORRECT_AS_EXTRACTED.
    record.textContent = needsReason ? "Record decision" : "Record: accept as extracted (confirms reason CORRECT_AS_EXTRACTED)";
    record.disabled = !selected() || (needsReason && !(confirm.checked || reason.value === "UNSURE"));
  };
  async function refreshSuggestion() {
    if (!selected()) return;
    const changed = action.value === "CORRECT" && value.value !== textOf(selected().original_value);
    const query = new URLSearchParams({ action: action.value, has_annotation: String(!!ctx.drawn), value_changed: String(changed) });
    const result = await json("/v1/playground/reason-suggestion?" + query);
    suggested = result.suggested;
    reason.replaceChildren(...result.allowed.map((c) => el("option", { value: c }, c)));
    reason.value = suggested;
    suggestion.textContent = "Suggested: " + suggested + " (confirm below, or choose UNSURE)";
    syncForm();
  }
  drawBtn.addEventListener("click", () => {
    ctx.drawEnabled = !ctx.drawEnabled;
    drawBtn.textContent = "Draw evidence box: " + (ctx.drawEnabled ? "on (drag on the page)" : "off");
    canvas.classList.toggle("drawing", ctx.drawEnabled);
  });
  for (const control of [action, value]) control.addEventListener("change", () => { confirm.checked = false; syncForm(); refreshSuggestion().catch(fail); });
  value.addEventListener("input", () => { confirm.checked = false; syncForm(); });
  canvas.addEventListener("mouseup", () => { syncForm(); refreshSuggestion().catch(fail); });
  confirm.addEventListener("change", syncForm);
  reason.addEventListener("change", syncForm);

  const cards = el("div", { class: "cards" });
  const renderCards = () => cards.replaceChildren(...occurrences.map((o, index) => {
    const d = latestDecision(o);
    return el("div", { class: "card" + (o.occurrence_id === ui.selected ? " selected" : ""), tabindex: "0", onclick: () => select(o.occurrence_id) },
      el("span", { class: "marker" }, index + 1), " ", el("strong", {}, o.field_id), " ", stateChip(o),
      el("div", {}, "machine-proposed: ", el("code", {}, textOf(o.original_value))),
      el("small", {}, "confidence: " + textOf(confidenceOf(o)) + " · " + o.element_type), " ",
      d ? chip(d.reason_code, "reason") : null,
      el("div", { class: "pagenav" },
        el("button", { type: "button", onclick: (e) => { e.stopPropagation(); select(o.occurrence_id); action.value = "ACCEPT"; confirm.checked = false; syncForm(); } }, "Accept"),
        el("button", { type: "button", onclick: (e) => { e.stopPropagation(); select(o.occurrence_id); action.value = "CORRECT"; confirm.checked = false; syncForm(); value.focus(); } }, "Edit"),
        el("button", { type: "button", onclick: (e) => {
          e.stopPropagation();
          const region = (o.evidence_regions || []).find((reg) => reg.page);
          if (region && region.page) { ui.page = region.page; ui.selected = o.occurrence_id; select(o.occurrence_id); if (isPdf) loadPdfPage(); else renderPageNav(); }
        } }, "Jump to box")));
  }));

  function renderDetail() {
    const o = selected();
    history.replaceChildren(); receipt.replaceChildren();
    if (!o) return;
    heading.textContent = "Review: " + o.field_id;
    proposed.textContent = "Machine-proposed value (kept for reference): " + textOf(o.original_value);
    const conflict = conflictOf(o);
    if (conflict) {
      history.append(el("div", { class: "conflict", role: "alert" }, el("h4", {}, "Reviewers disagree"),
        table([{ label: "Reviewer", key: "reviewer_id" }, { label: "Action", key: "action" },
          { label: "Value", render: (d) => textOf(d.corrected_value) }, { label: "Reason", key: "reason_code" },
          { label: "Time", render: (d) => d.decided_at || "" }], conflict),
        el("p", { class: "hint" }, "Resolution is an append-only administrator adjudication; this screen cannot overwrite any decision.")));
    }
    if (o.decisions.length) {
      history.append(el("h4", {}, "Field history"), table([
        { label: "Action", key: "action" }, { label: "Value", render: (d) => (d.action === "CORRECT" ? textOf(d.corrected_value) : "-") },
        { label: "Reason", render: (d) => chip(d.reason_code, "reason") }, { label: "Reviewer", key: "reviewer_id" },
        { label: "Time", render: (d) => d.decided_at || "" }, { label: "Note", render: (d) => d.reviewer_note || "" },
      ], o.decisions));
    }
    const r = receiptPanel(o, ui);
    if (r) receipt.append(r);
  }

  function select(id) {
    ui.selected = id; ctx.drawn = null; confirm.checked = false;
    const o = selected();
    value.value = o ? textOf(o.original_value) : "";
    action.value = "ACCEPT";
    const firstPage = o && (o.evidence_regions || []).find((reg) => reg.page);
    const previousPage = ui.page;
    if (firstPage) ui.page = firstPage.page;
    if (isPdf && ui.page !== previousPage) loadPdfPage();
    renderCards(); renderDetail(); renderPageNav(); syncForm();
    refreshSuggestion().catch(fail);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const occurrence = selected();
    if (!occurrence) return;
    let corrected = null;
    if (action.value === "CORRECT") {
      corrected = value.value;
      if (typeof occurrence.original_value !== "string") { try { corrected = JSON.parse(value.value); } catch (e) { /* keep text */ } }
    }
    const plainAccept = !edited();
    const body = {
      action: action.value, corrected_value: corrected,
      reason_code: plainAccept ? "CORRECT_AS_EXTRACTED" : reason.value, reason_confirmed: plainAccept ? true : confirm.checked,
      reason_suggestion: plainAccept ? null : suggested, note: note.value || null,
      annotation: ctx.drawn && ctx.image ? { page: ui.page, page_width: Math.round(ctx.pageW), page_height: Math.round(ctx.pageH), bbox: ctx.drawn, kind: "ADD" } : null,
    };
    try {
      const response = await api("/v1/playground/occurrences/" + occurrence.occurrence_id + "/review", {
        method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() } });
      const result = await response.json();
      ui.receipt = result.field_decision_id;
      await showRun(runId); // redraws with the selection, page and receipt preserved in `reviewUi`
    } catch (error) { message.textContent = error.message; message.className = "error"; }
  });

  form.append(heading, proposed,
    el("label", {}, "Outcome ", action), el("label", {}, "Corrected value ", value), reasonBlock,
    el("label", {}, "Note (not used as taxonomy) ", note), drawBtn, record, message, receipt, history);

  root.append(el("div", { class: "workspace" },
    el("div", { class: "pane page-pane" }, nav, pageNote, el("div", { class: "docwrap" }, stage)),
    el("div", { class: "pane field-pane" }, cards, form)));
  renderCards(); renderPageNav();
  if (ui.selected && selected()) select(ui.selected);
  return section("Epic 01 · Review workspace",
    el("p", { class: "hint" }, "Story 1.1 · Source beside region. 1.2 · Reason codes required on edits (suggestion above). 1.3 · Corrections append-only. "
      + "1.6–1.8 · Decision receipt after Record; conflict rows stay admin-adjudicated."),
    root);
}

function evidence(manifest) {
  if (!manifest) return el("p", {}, "No manifest recorded yet.");
  if (manifest.error) return el("p", { class: "error" }, manifest.error);
  const extraction = manifest.extraction || {};
  const rows = Object.entries(extraction).map(([field, value]) => ({ field, value }));
  const exceptions = manifest.exception_fields || [];
  return el("div", {},
    el("p", {}, "Acceptance: ", el("strong", {}, manifest.acceptance_state || "-"), "; exceptions: ", exceptions.join(", ") || "none"),
    rows.length ? table([
      { label: "Field", key: "field" },
      { label: "Value / evidence", render: (r) => el("pre", {}, pretty(r.value)) },
    ], rows) : el("p", {}, "No extraction recorded."));
}

// ---------------------------------------------------------------- packets (item 10)
async function showPackets() {
  renderTabs("Packets");
  const packets = await json("/v1/playground/packets");
  const inProgress = packets.filter((p) => p.status !== "COMPLETE" && p.status !== "FAILED");
  const complete = packets.filter((p) => p.status === "COMPLETE");
  const goSplit = () => { setHash("playground/split"); showProcessorWorkspace("split").catch(fail); };
  view.replaceChildren(studioWarnBanner(),
    section("Trade Finance · Packet workspace",
      el("p", { class: "hint" }, "Journey C · Playground Split on mixed_lc fans out child runs; link them in an LC packet."),
      el("p", {},
        el("button", { type: "button", onclick: goSplit }, "Try mixed_lc split sample"),
        " ",
        el("button", { type: "button", onclick: () => open("Playground") }, "Playground hub")),
      el("div", { class: "tiles" },
        tile("Packets", packets.length),
        tile("In progress", inProgress.length),
        tile("Complete", complete.length),
        tile("Cross-doc checks", "packet detail", "Run comparisons after assembly"))),
    section("All packets", packets.length ? table([
      { label: "Packet", render: (p) => short(p.packet_id) }, { label: "Type", render: (p) => p.sector_id + "/" + p.packet_type_id },
      { label: "Status", key: "status" }, { label: "Updated", key: "updated_at" },
    ], packets, (p) => showPacket(p.packet_id)) : el("p", {}, "No packets yet. Run Split on mixed_lc or attach runs via API.")),
    roadmap2027Drawer());
}

function findingCard(finding) {
  const items = Array.isArray(finding.evidence) ? finding.evidence : [];
  const scalar = (item) => Object.entries(item || {}).filter(([k, v]) => k !== "regions" && (v === null || ["string", "number", "boolean"].includes(typeof v) || Array.isArray(v)));
  return el("div", { class: "finding" },
    el("h3", {}, "Rule ", el("code", {}, finding.rule_id), " ", chip("review candidate", "amber"), " ", chip(finding.reason_code, "reason")),
    el("p", { class: "hint" }, "A finding opens a review item. It never accepts or rejects the packet."),
    el("div", { class: "sidebyside" }, items.map((item, index) => el("div", { class: "card" },
      el("h4", {}, (item.document_type_id || "document") + "." + (item.field_id || "field")),
      el("p", {}, el("strong", {}, "Value: "), textOf(item.normalized_value)),
      item.regions && item.regions.length ? el("p", { class: "hint" }, item.regions.length + " evidence region(s)") : null,
      el("dl", {}, scalar(item).map(([k, v]) => [el("dt", {}, k), el("dd", {}, textOf(v))]))))));
}

async function showPacket(packetId) {
  stopPolling();
  renderTabs("Packets");
  try {
    const [packet, documents, findings, events] = await Promise.all([
      json("/v1/packets/" + packetId), json("/v1/packets/" + packetId + "/documents"),
      json("/v1/packets/" + packetId + "/findings"), json("/v1/packets/" + packetId + "/events"),
    ]);
    const policyKey = packet.sector_id + "/" + packet.packet_type_id;
    const rulebookHint = PACKET_RULEBOOK_HINT[policyKey];
    const comparisonStatus = el("p", { class: "hint" }, "");
    const runComparisons = el("button", {
      type: "button",
      onclick: async () => {
        comparisonStatus.textContent = "Running cross-document checks…";
        try {
          const result = await api("/v1/packets/" + packetId + "/comparisons", {
            method: "POST",
            headers: { "Idempotency-Key": crypto.randomUUID() },
          });
          const body = await result.json();
          comparisonStatus.textContent = "Comparisons finished · status " + body.status;
          await showPacket(packetId);
        } catch (e) {
          comparisonStatus.textContent = e.message;
        }
      },
    }, "Run cross-document checks");
    let rulebookPanel = null;
    if (rulebookHint) {
      try {
        const detail = await json("/v1/playground/rule-catalogs/" + rulebookHint.sector_id + "/" + rulebookHint.rulebook_id);
        const enabled = (detail.catalog.rules || []).filter((r) => r.executable !== false);
        rulebookPanel = section("Rulebook",
          el("p", {}, el("strong", {}, detail.catalog.display_name), " (", rulebookHint.rulebook_id, ")"),
          el("button", { type: "button", onclick: () => setHash("types/rulebooks/" + rulebookHint.sector_id + "/" + rulebookHint.rulebook_id) }, "Open catalog"),
          el("p", { class: "hint" }, enabled.length + " executable rules pinned for this packet type."));
      } catch (_e) {
        rulebookPanel = null;
      }
    }
    view.replaceChildren(
      el("button", { onclick: () => open("Packets") }, "Back to packets"),
      section("Packet " + packet.packet_id, el("p", {}, "Status: ", el("strong", {}, packet.status)),
        rulebookPanel, runComparisons, comparisonStatus,
        el("pre", {}, pretty(packet.completeness))),
      section("Documents", el("pre", {}, pretty(documents))),
      section("Findings (review candidates only)", findings.length ? findings.map(findingCard) : el("p", {}, "No findings.")),
      section("Events", el("pre", {}, pretty(events))));
  } catch (error) { view.replaceChildren(); fail(error); }
}

// ---------------------------------------------------------------- evaluations (item 12)
function scoreTiles(metrics) {
  const source = metrics && metrics.metrics && typeof metrics.metrics === "object" ? metrics.metrics : metrics || {};
  const tiles = [];
  const walk = (prefix, value) => {
    if (value !== null && typeof value === "object" && !Array.isArray(value)) {
      for (const [k, v] of Object.entries(value)) walk(prefix ? prefix + "." + k : k, v);
    } else tiles.push(tile(prefix, textOf(value)));
  };
  walk("", source);
  return tiles;
}

function metricBundle(metrics) {
  return metrics && metrics.metrics && typeof metrics.metrics === "object" ? metrics.metrics : metrics || {};
}

function pickMetric(bundle, keys) {
  for (const key of keys) {
    if (bundle[key] === undefined) continue;
    const value = bundle[key];
    if (value && typeof value === "object" && !Array.isArray(value)) {
      if ("escaped" in value) return value.escaped ? "escape recorded" : "none recorded";
      if ("correct" in value) return value.correct ? "correct" : "incorrect";
    }
    return textOf(value);
  }
  return "not reported";
}

const FOUR_SCORES = [
  ["Extraction quality", ["field_exact_match", "field_completeness", "evidence_element_id_agreement", "omission", "fabrication"]],
  ["Escape safety", ["critical_escape", "downstream_decision_correct", "exception_detection"]],
  ["Calibration & routing", ["ece", "calibration_status", "share_routed_to_review"]],
  ["Economics", ["fully_loaded_cost_per_accepted_page", "fully_loaded_cost"]],
];

function fourScoreTiles(metrics) {
  const bundle = metricBundle(metrics);
  return el("div", { class: "tiles score-four" },
    FOUR_SCORES.map(([label, keys]) => tile(label, pickMetric(bundle, keys), "separate gate — never blended")));
}

async function showEvaluations() {
  renderTabs("Evaluate");
  const rows = await json("/v1/playground/evaluations");
  view.replaceChildren(studioWarnBanner(),
    section("Epic 03 · Eval harness",
      el("p", { class: "hint" }, "Story 3.1 · Baseline suites are append-only records. Story 3.2 · four scores side by side (see docs/scorecard-proposal.md)."),
      el("p", { class: "hint" }, "Epic 7.4 · Partner harness scores compare to these baselines on partner tenants — local Studio shows your tenant records only."),
      el("div", { class: "tiles" },
        tile("Recorded baselines", rows.length),
        tile("Held-out gate", rows.length ? "per manifest below" : "not run"),
        tile("Combined score", "none", "Rule 0 — veto escapes override blends")),
      ...(rows.length ? rows.map((r) => el("div", { class: "scorecard" },
        el("h3", {}, r.suite_id, " · ", r.route),
        el("p", { class: "hint" }, "manifest sha256 ", el("code", {}, r.manifest_sha256 || "unrecorded"), " · ", r.created_at),
        el("h4", {}, "Four scores"),
        fourScoreTiles(r.metrics),
        el("details", {}, el("summary", {}, "All reported metrics"), el("div", { class: "tiles" }, scoreTiles(r.metrics))))) :
        [el("p", {}, "No evaluation runs recorded. Run baseline eval via API or acceptance fixtures.")])),
    roadmap2027Drawer());
}

// ---------------------------------------------------------------- candidates & promotion (item 13), read-only
const NOT_REPORTED = chip("not reported", "neutral");

async function showCandidates() {
  renderTabs("Govern");
  const [rows, onboard] = await Promise.all([
    json("/v1/learning-candidates"),
    json("/v1/playground/onboarding-proposals").catch(() => []),
  ]);
  view.replaceChildren(el("button", { onclick: () => open("Govern") }, "Back to govern"),
    section("Non-Identified type proposals (not auto-registered)", onboard.length ? table([
      { label: "Run", render: (r) => el("button", { type: "button", onclick: () => showRun(r.run_id, "classify") }, short(r.run_id)) },
      { label: "Proposed type", key: "proposed_type_id" },
      { label: "Disposition", key: "disposition" },
      { label: "Reason", key: "reason_code" },
      { label: "Mutation", key: "runtime_mutation" },
      { label: "When", key: "recorded_at" },
    ], onboard) : el("p", {}, "No Non-Identified onboarding proposals for this tenant.")),
    section("Learning candidates (draft only, read-only gate view)", rows.length ? table([
    { label: "Candidate", render: (r) => short(r.candidate_id) }, { label: "Kind", key: "candidate_kind" },
    { label: "Element", key: "element_kind" }, { label: "Status", render: (r) => chip(r.status, "amber") },
    { label: "ECE", render: () => NOT_REPORTED.cloneNode(true) }, { label: "Cost", render: () => NOT_REPORTED.cloneNode(true) },
    { label: "Escapes", render: () => NOT_REPORTED.cloneNode(true) }, { label: "Created", key: "created_at" },
  ], rows) : el("p", {}, "NOT_CONFIGURED: no candidates exist for this tenant.")));
}

async function showPatterns() {
  const [snapshots, proposals] = await Promise.all([json("/v1/playground/patterns"), json("/v1/playground/pattern-proposals")]);
  const aggregate = el("button", { onclick: async () => {
    try { await api("/v1/playground/patterns/aggregate", { method: "POST" }); await showPatterns(); } catch (e) { fail(e); }
  } }, "Aggregate review decisions");
  const propose = async (snapshot) => {
    try {
      await api("/v1/playground/patterns/" + snapshot.snapshot_id + "/proposals", { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() } });
      await showPatterns();
    } catch (e) { fail(e); }
  };
  const counts = (obj) => Object.entries(obj || {}).map(([k, v]) => [chip(k + " × " + v, "reason"), " "]);
  renderTabs("Govern");
  view.replaceChildren(el("button", { onclick: () => open("Govern") }, "Back to govern"),
    section("Pattern memory (tenant-scoped, append-only)", aggregate, snapshots.length ? table([
      { label: "Document type", key: "document_type_id" }, { label: "Element", key: "element_type" },
      { label: "Layout", key: "layout_family" }, { label: "Samples", key: "sample_count" },
      { label: "Actions", render: (s) => counts(s.action_counts) }, { label: "Reasons", render: (s) => counts(s.reason_counts) },
    ], snapshots, propose) : el("p", {}, "No patterns yet."), el("p", {}, "Click a row (admin with training consent) to draft a review proposal. Proposals never change the runtime.")),
    section("Draft proposals", proposals.length ? el("pre", {}, pretty(proposals)) : el("p", {}, "None.")));
}

async function showRelease(releaseId) {
  const [detail, monitoring] = await Promise.all([json("/v1/releases/" + releaseId), json("/v1/releases/" + releaseId + "/monitoring")]);
  const latest = detail.evaluations[detail.evaluations.length - 1];
  view.replaceChildren(
    el("button", { onclick: () => open("Govern") }, "Back to govern"),
    section("Release " + short(releaseId) + " (read-only)", el("p", {}, "State: ", chip(detail.state, detail.state === "DEMOTED" ? "red" : "amber"),
      " · learning frozen: ", String(detail.learning_frozen)), el("p", { class: "hint" }, "Promotion, approval and rollback are administrator API operations and are deliberately not offered here.")),
    section("Gates", el("div", { class: "tiles" },
      tile("Held-out evaluation", latest ? latest.outcome : "none", latest ? (latest.reasons || []).join(", ") || "no reasons" : "not evaluated"),
      tile("Approval", detail.approval ? "approved" : "none", detail.approval ? "by " + detail.approval.approver_id : ""),
      tile("ECE", "not reported"), tile("Cost", "not reported"),
      tile("Critical escapes", latest && (latest.reasons || []).includes("critical_escape") ? "escaped" : latest ? "none recorded" : "not reported"))),
    section("Lifecycle", table([{ label: "From", key: "from_state" }, { label: "To", key: "to_state" }, { label: "Actor", key: "actor" },
      { label: "Reason", key: "reason" }, { label: "At", key: "created_at" }], detail.events)),
    section("Shadow/canary and tripwires", el("p", {}, "Decisions: ", monitoring.decisions.map((d) => d.mode + (d.served ? " served" : " not served") + " × " + d.n).join("; ") || "none"),
      monitoring.tripwires.length ? table([{ label: "Tripwire", key: "reason_code" }, { label: "Actor", key: "actor" }, { label: "Demoted", render: (t) => String(t.demoted) }], monitoring.tripwires) : el("p", {}, "No tripwires.")));
}

async function showPromotion() {
  renderTabs("Govern");
  const [status, releases] = await Promise.all([json("/v1/playground/promotion"), json("/v1/releases").catch(() => null)]);
  const shortcuts = el("p", {}, el("button", { onclick: () => showCandidates() }, "Candidates"),
    " ", el("button", { onclick: () => showPatterns() }, "Patterns"),
    " ", el("button", { onclick: () => showLedger() }, "Improvement ledger"),
    " ", el("button", { onclick: () => showCandidates() }, "Onboarding proposals"));
  const consentPanel = section("Epic 11 · Consent & labels",
    el("p", { class: "hint" }, "Story 11.1–11.2 · Training consent is carried in the Bearer token; review decisions feed pattern memory (draft only)."),
    el("p", {}, "Pattern proposals and candidates never change runtime behavior from this UI."));
  const gatePanel = section("Epic 11 · Recalibration gate",
    el("p", { class: "hint" }, "Story 11.4 · Releases advance only after held-out evaluation and approval — read-only here."),
    el("div", { class: "tiles" },
      tile("Learning freeze", status.learning_frozen ? "frozen" : "not frozen"),
      tile("Promotion UI", "disabled", "admin APIs only"),
      ...(status.releases_by_state ? Object.entries(status.releases_by_state).map(([state, n]) => tile(state, n)) : [])));
  if (releases === null) {
    view.replaceChildren(studioWarnBanner(), consentPanel, gatePanel,
      section("Epic 11 · Flywheel shortcuts", shortcuts),
      el("p", {}, "Freeze: " + (status.learning_frozen ? "frozen" : "not frozen") + ". The release list needs a reviewer or administrator token."),
      el("p", { class: "hint" }, "One-click promote and rollback are not exposed — admin APIs only."),
      roadmap2027Drawer());
    return;
  }
  view.replaceChildren(studioWarnBanner(), consentPanel, gatePanel,
    section("Epic 11 · Flywheel shortcuts", shortcuts),
    section("Releases (read-only)", releases.length ? table([
      { label: "Release", render: (r) => short(r.release_id) }, { label: "Candidate", render: (r) => r.candidate_kind + " " + short(r.candidate_id) },
      { label: "State", render: (r) => chip(r.state, r.state === "DEMOTED" ? "red" : "neutral") }, { label: "Created", key: "created_at" },
    ], releases, (r) => showRelease(r.release_id).catch(fail)) : el("p", {}, "NOT_CONFIGURED: no release exists for this tenant.")),
    roadmap2027Drawer());
}

async function refreshDevTokenButton() {
  const button = document.getElementById("dev-token");
  if (!button) return;
  try {
    const response = await fetch("/v1/playground/capabilities");
    if (!response.ok) return;
    const body = await response.json();
    button.classList.toggle("hidden", !body.dev_token_enabled);
  } catch (e) {
    button.classList.add("hidden");
  }
}

document.getElementById("dev-token").addEventListener("click", async () => {
  try {
    const response = await fetch("/v1/playground/dev-token", { method: "POST", headers: { "X-Studio-Tenant": "studio-tenant" } });
    if (!response.ok) throw new Error(response.statusText);
    const body = await response.json();
    sessionStorage.setItem("idp-token", body.token);
    who.textContent = "Dev token stored (expires in " + body.expires_in_seconds + "s).";
    await routeFromHash().catch(() => open("Process"));
  } catch (error) { who.textContent = error.message; }
});

document.getElementById("token-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const value = document.getElementById("token").value.trim();
  if (!value) return;
  sessionStorage.setItem("idp-token", value);
  document.getElementById("token").value = "";
  who.textContent = "Token stored for this tab only.";
  await open("Process");
});

window.addEventListener("hashchange", () => {
  if (ignoreNextHash) { ignoreNextHash = false; return; }
  routeFromHash().catch(fail);
});

refreshDevTokenButton();
mintDevTokenIfEnabled().then((ok) => {
  if (!ok && !token()) return;
  if (!who.textContent) who.textContent = "Token stored for this tab only.";
  return routeFromHash().catch(() => open("Process"));
}).catch(fail);

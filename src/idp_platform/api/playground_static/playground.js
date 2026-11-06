"use strict";
// Local playground UI. All server data is rendered with textContent only.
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
  for (const child of children.flat()) {
    if (child === null || child === undefined) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

const token = () => sessionStorage.getItem("idp-token") || "";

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

function table(columns, rows, onClick) {
  const head = el("tr", {}, columns.map((c) => el("th", {}, c.label)));
  const body = rows.map((row) => {
    const tr = el("tr", onClick ? { class: "click", onclick: () => onClick(row) } : {},
      columns.map((c) => el("td", {}, c.render ? c.render(row) : row[c.key])));
    return tr;
  });
  return el("table", {}, el("thead", {}, head), el("tbody", {}, body));
}

function section(title, ...content) {
  return el("section", {}, el("h2", {}, title), ...content);
}

function fail(error) {
  view.prepend(el("p", { class: "error", role: "alert" }, error.message));
}

function stopPolling() { if (timer) { clearInterval(timer); timer = null; } }

const TABS = { Runs: showRuns, Packets: showPackets, Evaluations: showEvaluations, Candidates: showCandidates, Promotion: showPromotion };

function renderTabs(active) {
  tabs.replaceChildren(...Object.keys(TABS).map((name) =>
    el("button", { class: name === active ? "active" : "", onclick: () => open(name) }, name)));
}

async function open(name) {
  stopPolling();
  renderTabs(name);
  view.replaceChildren(el("p", {}, "Loading…"));
  try { await TABS[name](); } catch (error) { view.replaceChildren(); fail(error); }
}

async function showRuns() {
  const runs = await json("/v1/playground/runs");
  const upload = el("form", { id: "upload", onsubmit: submitUpload },
    el("label", {}, "Document ", el("input", { type: "file", name: "file", required: "" })),
    el("label", {}, "Sector ", el("input", { name: "sector_id", value: "trade_finance", required: "" })),
    el("label", {}, "Document type ", el("input", { name: "document_type_id", value: "bill_of_lading", required: "" })),
    el("label", {}, "Version ", el("input", { name: "type_version", value: "v1", required: "" })),
    el("button", { type: "submit" }, "Submit package"));
  view.replaceChildren(
    section("Upload", upload),
    section("Runs", runs.length ? table([
      { label: "Run", render: (r) => short(r.run_id) }, { label: "Status", key: "status" },
      { label: "Node", key: "current_node" }, { label: "Document type", render: (r) => r.sector_id + "/" + r.document_type_id },
      { label: "Updated", key: "updated_at" },
    ], runs, (r) => showRun(r.run_id)) : el("p", {}, "No runs yet.")));
}

async function submitUpload(event) {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    const response = await api("/v1/packages", { method: "POST", body: form, headers: { "Idempotency-Key": crypto.randomUUID() } });
    const result = await response.json();
    await showRun(result.run_id);
  } catch (error) { fail(error); }
}

async function showRun(runId) {
  stopPolling();
  renderTabs("Runs");
  const draw = async () => {
    const data = await json("/v1/playground/runs/" + runId);
    view.replaceChildren(
      el("button", { onclick: () => open("Runs") }, "Back to runs"),
      section("Run " + data.run.run_id, el("p", {}, "Status: ", el("strong", {}, data.run.status), " at node ", data.run.current_node || "-")),
      section("Immutable pins", el("pre", {}, pretty(data.pins))),
      section("Artifacts", artifactList(runId, data.artifacts)),
      section("Extracted fields and evidence", evidence(data.manifest)),
      section("Registered field occurrences", data.field_occurrences.length ? table([
        { label: "Field", key: "field_id" }, { label: "Element", key: "element_type" },
        { label: "Original value", render: (o) => JSON.stringify(o.original_value) },
        { label: "Evidence regions", render: (o) => JSON.stringify(o.evidence_regions) },
        { label: "Decisions", render: (o) => o.decisions.length },
      ], data.field_occurrences) : el("p", {}, "None registered.")),
      section("Packets", data.packets.length ? table([
        { label: "Packet", render: (p) => short(p.packet_id) }, { label: "Document type", key: "document_type_id" }, { label: "Status", key: "status" },
      ], data.packets, (p) => showPacket(p.packet_id)) : el("p", {}, "Not part of a packet.")),
      section("Events", table([
        { label: "#", key: "event_id" }, { label: "Type", key: "event_type" }, { label: "At", key: "occurred_at" },
        { label: "Payload", render: (e) => JSON.stringify(e.payload) },
      ], data.events)));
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

function artifactList(runId, artifacts) {
  const holder = el("div", { class: "viewer" });
  const list = el("ul", {}, artifacts.map((a) => el("li", {},
    el("code", {}, a.role + ": " + a.artifact_id), " ", el("small", {}, a.media_type + " sha256 " + short(a.sha256) + "…"), " ",
    el("button", { onclick: () => preview(runId, a, holder) }, "View"))));
  return el("div", {}, list, holder);
}

async function preview(runId, artifact, holder) {
  holder.replaceChildren(el("p", {}, "Loading artifact…"));
  try {
    const response = await api("/v1/playground/runs/" + runId + "/artifacts/" + artifact.artifact_id.split("/").map(encodeURIComponent).join("/"));
    const type = response.headers.get("content-type") || "";
    const blob = await response.blob();
    if (type.startsWith("image/")) holder.replaceChildren(el("img", { src: URL.createObjectURL(blob), alt: artifact.artifact_id }));
    else if (type === "application/pdf") holder.replaceChildren(el("iframe", { src: URL.createObjectURL(blob), title: artifact.artifact_id }));
    else holder.replaceChildren(el("pre", {}, type === "application/json" ? pretty(JSON.parse(await blob.text())) : "Binary artifact (" + blob.size + " bytes)"));
  } catch (error) { holder.replaceChildren(el("p", { class: "error" }, error.message)); }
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

async function showPackets() {
  const packets = await json("/v1/playground/packets");
  view.replaceChildren(section("Packets", packets.length ? table([
    { label: "Packet", render: (p) => short(p.packet_id) }, { label: "Type", render: (p) => p.sector_id + "/" + p.packet_type_id },
    { label: "Status", key: "status" }, { label: "Updated", key: "updated_at" },
  ], packets, (p) => showPacket(p.packet_id)) : el("p", {}, "No packets yet.")));
}

async function showPacket(packetId) {
  stopPolling();
  renderTabs("Packets");
  try {
    const [packet, documents, findings, events] = await Promise.all([
      json("/v1/packets/" + packetId), json("/v1/packets/" + packetId + "/documents"),
      json("/v1/packets/" + packetId + "/findings"), json("/v1/packets/" + packetId + "/events"),
    ]);
    view.replaceChildren(
      el("button", { onclick: () => open("Packets") }, "Back to packets"),
      section("Packet " + packet.packet_id, el("p", {}, "Status: ", el("strong", {}, packet.status)), el("pre", {}, pretty(packet.completeness))),
      section("Documents", el("pre", {}, pretty(documents))),
      section("Findings (review candidates only)", findings.length ? el("pre", {}, pretty(findings)) : el("p", {}, "No findings.")),
      section("Events", el("pre", {}, pretty(events))));
  } catch (error) { view.replaceChildren(); fail(error); }
}

async function showEvaluations() {
  const rows = await json("/v1/playground/evaluations");
  view.replaceChildren(section("Evaluations (admin)", rows.length ? table([
    { label: "Suite", key: "suite_id" }, { label: "Route", key: "route" }, { label: "Manifest", render: (r) => short(r.manifest_sha256) },
    { label: "Metrics", render: (r) => el("pre", {}, pretty(r.metrics)) }, { label: "At", key: "created_at" },
  ], rows) : el("p", {}, "No evaluation runs recorded.")));
}

async function showCandidates() {
  const rows = await json("/v1/learning-candidates");
  view.replaceChildren(section("Learning candidates (draft only)", rows.length ? table([
    { label: "Candidate", render: (r) => short(r.candidate_id) }, { label: "Kind", key: "candidate_kind" },
    { label: "Element", key: "element_kind" }, { label: "Status", key: "status" }, { label: "Created", key: "created_at" },
  ], rows) : el("p", {}, "No candidates.")));
}

async function showPromotion() {
  const status = await json("/v1/playground/promotion");
  view.replaceChildren(section("Promotion status", el("pre", {}, pretty(status))));
}

document.getElementById("token-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  sessionStorage.setItem("idp-token", document.getElementById("token").value.trim());
  document.getElementById("token").value = "";
  who.textContent = "Token stored for this tab only.";
  await open("Runs");
});

if (token()) { who.textContent = "Token stored for this tab only."; open("Runs"); }

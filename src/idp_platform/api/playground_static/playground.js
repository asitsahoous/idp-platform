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

const TABS = { Runs: showRuns, Packets: showPackets, Evaluations: showEvaluations, Candidates: showCandidates, Patterns: showPatterns, Promotion: showPromotion };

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
      section("Human review (append-only)", reviewPanel(runId, data)),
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

const ACTIONS = ["ACCEPT", "CORRECT", "MISSING", "AMBIGUOUS", "UNSUPPORTED", "ESCALATE"];

// Review panel: page overlay with parser evidence boxes, reviewer-drawn boxes,
// and a form that appends one decision (and optionally one new evidence box).
function reviewPanel(runId, data) {
  const occurrences = data.field_occurrences;
  const source = data.artifacts.find((a) => a.role === "source");
  const root = el("div", {});
  const ctx = { image: null, canvas: null, selected: null, drawing: false, start: null, drawn: null, drawEnabled: false };

  const seed = el("button", { onclick: async () => {
    try { await api("/v1/playground/runs/" + runId + "/occurrences", { method: "POST" }); await showRun(runId); } catch (e) { fail(e); }
  } }, "Prepare review items from manifest");
  if (!occurrences.length) {
    root.append(el("p", {}, data.manifest && !data.manifest.error ? "No review items yet." : "Review items appear once the run has a verified manifest."), seed);
    return root;
  }
  root.append(seed);

  const stage = el("div", { class: "stage" });
  const canvas = el("canvas", { class: "overlay" });
  ctx.canvas = canvas;
  const redraw = () => {
    const image = ctx.image;
    if (!image) return;
    canvas.width = image.clientWidth; canvas.height = image.clientHeight;
    const scale = image.clientWidth / image.naturalWidth;
    const g = canvas.getContext("2d");
    const box = (b, color) => { g.strokeStyle = color; g.lineWidth = 2; g.strokeRect(b[0] * scale, b[1] * scale, (b[2] - b[0]) * scale, (b[3] - b[1]) * scale); };
    const occ = ctx.selected;
    if (occ) {
      for (const region of occ.evidence_regions) if (region.bbox && (region.page || 1) === 1) box(region.bbox, "#1f6feb");
      for (const a of occ.annotations) if (a.page === 1) box(a.bbox, "#1a7f37");
    }
    if (ctx.drawn) box(ctx.drawn, "#d97706");
  };
  const toNatural = (event) => {
    const rect = canvas.getBoundingClientRect(), image = ctx.image;
    const k = image.naturalWidth / rect.width;
    const clamp = (v, max) => Math.max(0, Math.min(max, v));
    return [clamp((event.clientX - rect.left) * k, image.naturalWidth), clamp((event.clientY - rect.top) * k, image.naturalHeight)];
  };
  canvas.addEventListener("mousedown", (e) => { if (ctx.drawEnabled) { ctx.start = toNatural(e); ctx.drawing = true; } });
  canvas.addEventListener("mousemove", (e) => {
    if (!ctx.drawing) return;
    const p = toNatural(e);
    ctx.drawn = [Math.min(ctx.start[0], p[0]), Math.min(ctx.start[1], p[1]), Math.max(ctx.start[0], p[0]), Math.max(ctx.start[1], p[1])].map(Math.round);
    redraw();
  });
  window.addEventListener("mouseup", () => { ctx.drawing = false; });

  if (source && source.media_type.startsWith("image/")) {
    api("/v1/playground/runs/" + runId + "/artifacts/" + source.artifact_id.split("/").map(encodeURIComponent).join("/"))
      .then((r) => r.blob()).then((blob) => {
        const image = el("img", { alt: "Source page", src: URL.createObjectURL(blob) });
        image.addEventListener("load", () => { ctx.image = image; redraw(); });
        stage.append(image, canvas);
      }).catch(fail);
  } else {
    stage.append(el("p", {}, "The source is not an image page, so the overlay is unavailable; evidence regions are listed below and boxes cannot be drawn."));
  }

  const form = el("form", { class: "review-form" });
  const fieldLabel = el("h3", {}, "Select a field");
  const info = el("pre", {});
  const action = el("select", { name: "action" }, ACTIONS.map((a) => el("option", { value: a }, a)));
  const value = el("input", { name: "corrected_value", type: "text" });
  const reason = el("select", { name: "reason_code" });
  const suggestion = el("small", {});
  const confirm = el("input", { type: "checkbox", name: "confirm" });
  const note = el("textarea", { name: "note", maxlength: "1000", rows: "2" });
  const drawBtn = el("button", { type: "button" }, "Draw evidence box: off");
  const message = el("p", {});
  let suggested = null;

  async function refreshSuggestion() {
    if (!ctx.selected) return;
    const changed = action.value === "CORRECT" && value.value !== textOf(ctx.selected.original_value);
    const query = new URLSearchParams({ action: action.value, has_annotation: String(!!ctx.drawn), value_changed: String(changed) });
    const result = await json("/v1/playground/reason-suggestion?" + query);
    suggested = result.suggested;
    reason.replaceChildren(...result.allowed.map((c) => el("option", { value: c }, c)));
    reason.value = suggested;
    suggestion.textContent = "Suggested: " + suggested + " (confirm below, or choose UNSURE)";
  }
  const textOf = (v) => (typeof v === "string" ? v : JSON.stringify(v));
  drawBtn.addEventListener("click", () => {
    ctx.drawEnabled = !ctx.drawEnabled;
    drawBtn.textContent = "Draw evidence box: " + (ctx.drawEnabled ? "on (drag on the page)" : "off");
    canvas.classList.toggle("drawing", ctx.drawEnabled);
  });
  for (const control of [action, value, canvas]) control.addEventListener(control === canvas ? "mouseup" : "change", () => refreshSuggestion().catch(fail));

  function select(occurrence) {
    ctx.selected = occurrence; ctx.drawn = null;
    fieldLabel.textContent = "Review: " + occurrence.field_id;
    info.textContent = pretty({ original_value: occurrence.original_value, evidence_regions: occurrence.evidence_regions,
      decisions: occurrence.decisions.map((d) => ({ action: d.action, reason_code: d.reason_code, reviewer: d.reviewer_id, value: d.corrected_value })),
      annotations: occurrence.annotations.map((a) => ({ page: a.page, bbox: a.bbox, reviewer: a.reviewer_id })) });
    value.value = textOf(occurrence.original_value);
    redraw();
    refreshSuggestion().catch(fail);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!ctx.selected) return;
    const occurrence = ctx.selected;
    let corrected = null;
    if (action.value === "CORRECT") {
      corrected = value.value;
      if (typeof occurrence.original_value !== "string") { try { corrected = JSON.parse(value.value); } catch (e) { /* keep text */ } }
    }
    const body = {
      action: action.value, corrected_value: corrected, reason_code: reason.value, reason_confirmed: confirm.checked,
      reason_suggestion: suggested, note: note.value || null,
      annotation: ctx.drawn && ctx.image ? { page: 1, page_width: ctx.image.naturalWidth, page_height: ctx.image.naturalHeight, bbox: ctx.drawn, kind: "ADD" } : null,
    };
    try {
      const response = await api("/v1/playground/occurrences/" + occurrence.occurrence_id + "/review", {
        method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() } });
      const result = await response.json();
      message.textContent = "Recorded decision " + short(result.field_decision_id) + "; the runtime was not changed.";
      await showRun(runId);
    } catch (error) { message.textContent = error.message; message.className = "error"; }
  });

  form.append(fieldLabel, info,
    el("label", {}, "Outcome ", action), el("label", {}, "Corrected value ", value),
    el("label", {}, "Reason ", reason), suggestion,
    el("label", {}, confirm, " I confirm this reason code"),
    el("label", {}, "Note (not used as taxonomy) ", note), drawBtn,
    el("button", { type: "submit" }, "Record decision"), message);

  root.append(table([
    { label: "Field", key: "field_id" }, { label: "Element", key: "element_type" },
    { label: "Original value", render: (o) => textOf(o.original_value) },
    { label: "Decisions", render: (o) => o.decisions.map((d) => d.action).join(", ") || "-" },
    { label: "Boxes", render: (o) => o.annotations.length },
  ], occurrences, select), el("div", { class: "review-layout" }, stage, form));
  return root;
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

async function showPatterns() {
  const [snapshots, proposals] = await Promise.all([json("/v1/playground/patterns"), json("/v1/playground/pattern-proposals")]);
  const aggregate = el("button", { onclick: async () => {
    try { await api("/v1/playground/patterns/aggregate", { method: "POST" }); await open("Patterns"); } catch (e) { fail(e); }
  } }, "Aggregate review decisions");
  const propose = async (snapshot) => {
    try {
      await api("/v1/playground/patterns/" + snapshot.snapshot_id + "/proposals", { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() } });
      await open("Patterns");
    } catch (e) { fail(e); }
  };
  view.replaceChildren(
    section("Pattern memory (tenant-scoped, append-only)", aggregate, snapshots.length ? table([
      { label: "Document type", key: "document_type_id" }, { label: "Element", key: "element_type" },
      { label: "Layout", key: "layout_family" }, { label: "Samples", key: "sample_count" },
      { label: "Actions", render: (s) => JSON.stringify(s.action_counts) }, { label: "Reasons", render: (s) => JSON.stringify(s.reason_counts) },
    ], snapshots, propose) : el("p", {}, "No patterns yet."), el("p", {}, "Click a row (admin with training consent) to draft a review proposal. Proposals never change the runtime.")),
    section("Draft proposals", proposals.length ? el("pre", {}, pretty(proposals)) : el("p", {}, "None.")));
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

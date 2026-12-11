// Plain JS, no build step.
// SECURITY: ticket text is customer-written (untrusted). It is always inserted with
// textContent, never innerHTML, so a ticket containing <script> is shown as text (no XSS).

const $ = (id) => document.getElementById(id);
const FILTERS = ["category", "priority", "team", "sentiment"];
const PRIORITY_COLORS = { P1: "#c62828", P2: "#e8710a", P3: "#2f5bea", P4: "#9ca3af" };
let catChart, teamChart, selectedId = null;

// ---------- API helper ----------
async function api(url, { method = "GET", json, form } = {}) {
  const headers = {};
  const key = $("api-key").value.trim();
  if (key) headers["X-API-Key"] = key;
  let body;
  if (json) { headers["Content-Type"] = "application/json"; body = JSON.stringify(json); }
  if (form) body = form; // browser sets the multipart boundary itself
  const res = await fetch(url, { method, headers, body });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d.map((e) => `${e.loc?.slice(-1)[0]}: ${e.msg}`).join(", ") : d || res.statusText);
  }
  return data;
}

function el(tag, text, className) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (className) e.className = className;
  return e;
}

function badge(text, extra = "") { return el("span", text, `badge ${extra}`); }

function setBusy(on, msg = "Triaging…") {
  $("busy").hidden = !on;
  $("busy").textContent = msg;
  for (const id of ["triage-btn", "sample-btn"]) $(id).disabled = on;
  $("upload-btn").disabled = on || !$("csv").files.length;
}

function showError(msg) { $("error").textContent = msg || ""; }

// ---------- input ----------
$("body").addEventListener("input", () => { $("counter").textContent = `${$("body").value.length} / 2000`; });

$("triage-btn").addEventListener("click", async () => {
  showError("");
  const body = $("body").value.trim();
  if (body.length < 3) return showError("Paste a ticket first (at least 3 characters).");
  setBusy(true);
  try {
    const t = await api("/api/triage", { method: "POST", json: { body, subject: $("subject").value.trim() || null } });
    showDetail(t);
    await refresh();
  } catch (e) { showError(e.message); } finally { setBusy(false); }
});

async function runBatch(url, form, label) {
  showError("");
  setBusy(true, label);
  try {
    const res = await api(url, { method: "POST", form });
    const extra = res.skipped ? ` (${res.skipped} empty/invalid rows skipped)` : "";
    $("busy").hidden = false;
    await refresh();
    showError("");
    $("file-name").textContent = `Triaged ${res.tickets.length} tickets${extra}`;
  } catch (e) { showError(e.message); } finally { setBusy(false); }
}

$("sample-btn").addEventListener("click", () => runBatch("/api/triage/samples", null, "Triaging sample tickets… (~15s with AI)"));

$("upload-btn").addEventListener("click", () => {
  const file = $("csv").files[0];
  if (!file) return;
  if (file.size > 200_000) return showError("CSV too large (max 200 KB).");
  const form = new FormData();
  form.append("file", file);
  runBatch("/api/triage/batch", form, "Triaging CSV…");
});

$("csv").addEventListener("change", () => {
  const f = $("csv").files[0];
  $("file-name").textContent = f ? f.name : "";
  $("upload-btn").disabled = !f;
});

// Drag and drop onto the drop zone
const drop = $("drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => {
  const f = e.dataTransfer.files[0];
  if (!f || !f.name.toLowerCase().endsWith(".csv")) return showError("Please drop a .csv file.");
  const dt = new DataTransfer();
  dt.items.add(f);
  $("csv").files = dt.files;
  $("csv").dispatchEvent(new Event("change"));
});

// ---------- detail card (the "result" view from the brief) ----------
function showDetail(t) {
  selectedId = t.id;
  const box = $("latest");
  box.replaceChildren($("detail-tpl").content.cloneNode(true));
  box.hidden = false;
  box.querySelector(".d-title").textContent = `Ticket #${t.external_id || t.id}`;
  const badges = box.querySelector(".badges");
  badges.append(badge(t.category), badge(`${t.priority} · ${priorityName(t.priority)}`, t.priority),
    badge(t.sentiment, t.sentiment));
  if (t.source === "rules") badges.append(badge("rules fallback", "rules"));
  else if (t.attempts > 1) badges.append(badge(`AI · ${t.attempts} attempts`));
  box.querySelector(".d-route").textContent = `Route to: ${t.team} team`;
  box.querySelector(".d-summary").textContent = t.summary;
  box.querySelector(".d-body").textContent = (t.subject ? `${t.subject}\n\n` : "") + t.body;

  const reply = box.querySelector(".d-reply");
  const msg = box.querySelector(".d-msg");
  const editBtn = box.querySelector(".d-edit");
  reply.value = t.reply;

  box.querySelector(".d-copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(reply.value); msg.textContent = "Copied"; }
    catch { reply.select(); msg.textContent = "Press Ctrl+C to copy"; }
  });
  editBtn.addEventListener("click", async () => {
    if (reply.readOnly) { reply.readOnly = false; reply.focus(); editBtn.textContent = "Save"; return; }
    try {
      await api(`/api/tickets/${t.id}`, { method: "PATCH", json: { reply: reply.value.trim() } });
      reply.readOnly = true; editBtn.textContent = "Edit"; msg.textContent = "Saved";
      loadTable();
    } catch (e) { msg.textContent = e.message; }
  });
  box.querySelector(".d-close").addEventListener("click", () => { box.hidden = true; selectedId = null; });
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function priorityName(p) { return { P1: "Critical", P2: "High", P3: "Normal", P4: "Low" }[p] || p; }

// ---------- filters, table ----------
function filterQuery() {
  const p = new URLSearchParams();
  for (const f of FILTERS) { const v = $(`f-${f}`).value; if (v) p.set(f, v); }
  const q = $("f-q").value.trim();
  if (q) p.set("q", q);
  return p.toString();
}

async function loadTable() {
  const tickets = await api(`/api/tickets?${filterQuery()}`);
  const rows = $("rows");
  rows.replaceChildren();
  $("empty").hidden = tickets.length > 0;
  for (const t of tickets) {
    const tr = el("tr");
    const pri = el("td"); pri.append(badge(t.priority, t.priority));
    const sen = el("td"); sen.append(badge(t.sentiment, t.sentiment));
    const del = el("button", "✕", "link danger");
    del.title = "Delete";
    del.addEventListener("click", async (e) => {
      e.stopPropagation();
      if (!confirm("Delete this ticket?")) return;
      await api(`/api/tickets/${t.id}`, { method: "DELETE" }).catch((err) => showError(err.message));
      if (selectedId === t.id) $("latest").hidden = true;
      refresh();
    });
    const delTd = el("td"); delTd.append(del);
    tr.append(el("td", t.external_id || `#${t.id}`), el("td", t.summary), el("td", t.category), pri, sen,
      el("td", t.team), delTd);
    tr.addEventListener("click", () => showDetail(t));
    rows.append(tr);
  }
}

// ---------- dashboard ----------
async function loadStats() {
  const s = await api(`/api/stats?${filterQuery()}`);
  $("k-total").textContent = s.total;
  $("k-p1").textContent = s.by_priority.P1;
  $("k-frus").textContent = s.total ? `${Math.round((100 * s.by_sentiment.Frustrated) / s.total)}%` : "0%";
  $("k-ai").textContent = s.total ? `${Math.round((100 * (s.by_source.llm || 0)) / s.total)}%` : "0%";

  const cats = Object.keys(s.category_by_priority);
  const datasets = Object.keys(PRIORITY_COLORS).map((p) => ({
    label: p, backgroundColor: PRIORITY_COLORS[p],
    data: cats.map((c) => s.category_by_priority[c][p]),
  }));
  if (!catChart) {
    catChart = new Chart($("chart-cat"), {
      type: "bar",
      data: { labels: cats, datasets },
      options: {
        indexAxis: "y", maintainAspectRatio: false, animation: false,
        scales: { x: { stacked: true, ticks: { precision: 0 } }, y: { stacked: true } },
        plugins: { legend: { position: "bottom" } },
      },
    });
  } else { catChart.data.datasets = datasets; catChart.update(); }

  const teams = Object.keys(s.by_team);
  if (!teamChart) {
    teamChart = new Chart($("chart-team"), {
      type: "bar",
      data: { labels: teams, datasets: [{ label: "Tickets", data: teams.map((t) => s.by_team[t]), backgroundColor: "#2f5bea" }] },
      options: { maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } },
        scales: { y: { ticks: { precision: 0 } } } },
    });
  } else { teamChart.data.datasets[0].data = teams.map((t) => s.by_team[t]); teamChart.update(); }
}

async function refresh() {
  try { await Promise.all([loadTable(), loadStats()]); } catch (e) { showError(e.message); }
}

for (const f of FILTERS) $(`f-${f}`).addEventListener("change", refresh);
let qTimer;
$("f-q").addEventListener("input", () => { clearTimeout(qTimer); qTimer = setTimeout(refresh, 250); });

$("clear-btn").addEventListener("click", async () => {
  if (!confirm("Delete ALL tickets? This cannot be undone.")) return;
  try { await api("/api/tickets", { method: "DELETE" }); $("latest").hidden = true; refresh(); }
  catch (e) { showError(e.message); }
});

// ---------- init ----------
async function init() {
  try {
    const m = await api("/api/meta");
    const opts = { category: m.categories, priority: m.priorities, team: m.teams, sentiment: m.sentiments };
    for (const f of FILTERS) for (const v of opts[f]) $(`f-${f}`).append(new Option(v, v));
    const pill = $("status");
    pill.textContent = m.ai_enabled ? "AI online" : "No API key: rules fallback";
    pill.className = `pill ${m.ai_enabled ? "ok" : "warn"}`;
  } catch (e) { showError(e.message); }
  refresh();
}
init();

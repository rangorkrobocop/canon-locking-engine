const state = {
  seriesList: [],
  currentSeriesId: null,
  bible: null,
  activeView: "overview",
  factFilter: "ALL",
  search: "",
};

const VIEW_TITLES = {
  overview: "Overview",
  approvals: "Approvals",
  conflicts: "Conflicts",
  knowledge: "Knowledge (K / B / I / U)",
  ingest: "Ingest Books 1..N",
  audit: "Audit Draft (Book N+1)",
  fragments: "Extracted Fragments",
  schemas: "Series Schemas",
};

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  const text = await res.text();
  let data = null;
  try {
    data = JSON.parse(text);
  } catch {
    data = text;
  }
  if (!res.ok) {
    throw new Error(typeof data === "object" && data?.detail ? JSON.stringify(data.detail) : text);
  }
  return data;
}

async function checkHealth() {
  const badge = document.getElementById("health-badge");
  try {
    const data = await api("/health");
    badge.textContent = `canon-api · ${data.canon_version}`;
  } catch {
    badge.textContent = "canon-api · offline";
  }
}

async function loadSeriesList(selectId = null) {
  const select = document.getElementById("series-select");
  try {
    state.seriesList = await api("/api/series");
  } catch {
    state.seriesList = [];
  }

  if (state.seriesList.length === 0) {
    select.innerHTML = `<option value="">No series yet</option>`;
    state.currentSeriesId = null;
    state.bible = null;
    renderAll();
    return;
  }

  select.innerHTML = state.seriesList
    .map((s) => `<option value="${esc(s.series_id)}">${esc(s.title)}</option>`)
    .join("");

  const target = selectId || state.currentSeriesId || state.seriesList[0].series_id;
  select.value = target;
  state.currentSeriesId = select.value;
  await loadBible();
}

async function loadBible() {
  if (!state.currentSeriesId) return;
  try {
    state.bible = await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/bible`);
  } catch {
    state.bible = null;
  }
  renderAll();
}

function updateCounts() {
  const facts = state.bible?.facts || [];
  const conflicts = (state.bible?.conflicts || []).filter((c) => !c.resolved);
  const snaps = state.bible?.knowledge_snapshots || [];
  const frags = state.bible?.fragments || [];

  document.getElementById("nav-count-approvals").textContent = facts.filter((f) => f.status !== "C").length;
  document.getElementById("nav-count-conflicts").textContent = conflicts.length;
  document.getElementById("nav-count-knowledge").textContent = snaps.length;
  document.getElementById("nav-count-fragments").textContent = frags.length;
}

function renderFactRow(f, fragMap, showApprove = true) {
  const frag = f.fragment_id ? fragMap[f.fragment_id] : null;
  const sub = frag
    ? `Vol ${frag.volume_number} · Ch ${frag.chapter_number} (L${frag.line_start}-${frag.line_end}) — "${frag.excerpt}"`
    : `Vol ${f.volume_number} · Ch ${f.chapter_number} · ${f.layer}`;
  const action =
    showApprove && f.status !== "C"
      ? `<button class="btn-outline btn-sm btn-approve" data-fact-id="${esc(f.fact_id)}">Approve</button>`
      : "";
  return `
    <div class="list-row">
      <div class="row-left">
        <div class="row-icon icon-${esc(f.status)}">${esc(f.status)}</div>
        <div>
          <div class="row-title">${esc(f.entity_name)} · <span class="code-chip">${esc(f.attribute)} = ${esc(f.value)}</span></div>
          <div class="row-sub">${esc(sub)}</div>
        </div>
      </div>
      <div class="row-right">
        <span class="pill pill-${esc(f.status)}">${f.status === "C" ? "Canonical" : "Proposed"}</span>
        ${f.timeline_day != null ? `<span class="subtitle">Day ${f.timeline_day}</span>` : ""}
        ${action}
      </div>
    </div>
  `;
}

function renderOverview() {
  const titleEl = document.getElementById("overview-title");
  const metricsEl = document.getElementById("overview-metrics");
  const listEl = document.getElementById("overview-list");

  if (!state.bible) {
    titleEl.textContent = "Canon Bible";
    metricsEl.innerHTML = "";
    listEl.innerHTML = `<div class="empty-state">Create a series using <strong>+ New series</strong> to begin.</div>`;
    return;
  }

  const s = state.bible.series;
  const facts = state.bible.facts || [];
  const canonCount = facts.filter((f) => f.status === "C").length;
  const propCount = facts.filter((f) => f.status !== "C").length;
  const openConf = (state.bible.conflicts || []).filter((c) => !c.resolved).length;

  titleEl.textContent = s.title;
  metricsEl.innerHTML = `
    <span>Established [C]<strong>${canonCount}</strong></span>
    <span>Proposed [P]<strong>${propCount}</strong></span>
    <span>Open conflicts<strong>${openConf}</strong></span>
    <span>Volumes (N)<strong>${s.planned_volumes}</strong></span>
    <span>Version<strong>${esc(s.canon_version)}</strong></span>
  `;

  const q = state.search.toLowerCase();
  const filtered = facts.filter((f) => {
    if (state.factFilter !== "ALL" && f.status !== state.factFilter) return false;
    if (!q) return true;
    return `${f.entity_name} ${f.attribute} ${f.value}`.toLowerCase().includes(q);
  });

  if (filtered.length === 0) {
    listEl.innerHTML = `<div class="empty-state">No matching facts. Use <strong>Ingest Books 1..N</strong> to extract facts from prose.</div>`;
    return;
  }

  const fragMap = Object.fromEntries((state.bible.fragments || []).map((fr) => [fr.fragment_id, fr]));
  listEl.innerHTML = `
    <div class="section-header"><span>Tracked Facts <span class="count-pill">${filtered.length}</span></span></div>
    <div class="list-group">${filtered.map((f) => renderFactRow(f, fragMap, true)).join("")}</div>
  `;
}

function renderApprovals() {
  const el = document.getElementById("approvals-list");
  const pending = (state.bible?.facts || []).filter((f) => f.status !== "C");
  if (pending.length === 0) {
    el.innerHTML = `<div class="empty-state">All extracted facts are approved.</div>`;
    return;
  }
  const fragMap = Object.fromEntries((state.bible?.fragments || []).map((fr) => [fr.fragment_id, fr]));
  el.innerHTML = `
    <div class="section-header"><span>Pending [P] → [C] <span class="count-pill">${pending.length}</span></span></div>
    <div class="list-group">${pending.map((f) => renderFactRow(f, fragMap, true)).join("")}</div>
  `;
}

function renderConflicts() {
  const el = document.getElementById("conflicts-list");
  const conflicts = state.bible?.conflicts || [];
  if (conflicts.length === 0) {
    el.innerHTML = `<div class="empty-state">No persisted conflicts for this series.</div>`;
    return;
  }
  el.innerHTML = `
    <div class="section-header"><span>Recorded Conflicts <span class="count-pill">${conflicts.length}</span></span></div>
    <div class="list-group">
      ${conflicts
        .map(
          (c) => `
          <div class="list-row">
            <div class="row-left">
              <div class="row-icon icon-ERROR">!</div>
              <div>
                <div class="row-title">${esc(c.description)}</div>
                <div class="row-sub"><span class="code-chip">${esc(c.conflict_type)}</span></div>
              </div>
            </div>
            <div class="row-right">
              <span class="pill ${c.resolved ? "pill-C" : "pill-ERROR"}">${c.resolved ? "Resolved" : esc(c.severity)}</span>
              ${!c.resolved ? `<button class="btn-outline btn-sm btn-resolve" data-conflict-id="${esc(c.conflict_id)}">Resolve</button>` : ""}
            </div>
          </div>
        `
        )
        .join("")}
    </div>
  `;
}

function renderKnowledge() {
  const el = document.getElementById("knowledge-list");
  const snaps = state.bible?.knowledge_snapshots || [];
  if (snaps.length === 0) {
    el.innerHTML = `<div class="empty-state">No epistemic snapshots recorded yet.</div>`;
    return;
  }
  el.innerHTML = `
    <div class="section-header"><span>Character Knowledge States <span class="count-pill">${snaps.length}</span></span></div>
    <div class="list-group">
      ${snaps
        .map(
          (k) => `
          <div class="list-row">
            <div class="row-left">
              <div class="row-icon icon-INFO">${esc(k.level)}</div>
              <div>
                <div class="row-title">${esc(k.character_name || k.perspective)} · <span class="code-chip">${esc(k.fact_id)}</span></div>
                <div class="row-sub">${esc(k.source_description || "Tracked epistemic state")}</div>
              </div>
            </div>
            <div class="row-right">
              <span class="pill ${k.level === "K" ? "pill-C" : "pill-P"}">${esc(k.level)}</span>
              <span class="subtitle">Vol ${k.volume_number} · Ch ${k.chapter_number}</span>
            </div>
          </div>
        `
        )
        .join("")}
    </div>
  `;
}

function renderFragments() {
  const el = document.getElementById("fragments-list");
  const frags = state.bible?.fragments || [];
  if (frags.length === 0) {
    el.innerHTML = `<div class="empty-state">No fragments ingested yet.</div>`;
    return;
  }
  el.innerHTML = `
    <div class="section-header"><span>Source Spans <span class="count-pill">${frags.length}</span></span></div>
    <div class="list-group">
      ${frags
        .map(
          (fr) => `
          <div class="list-row">
            <div class="row-left">
              <div class="row-icon icon-INFO">§</div>
              <div>
                <div class="row-title">${esc(fr.artifact_id)} · Vol ${fr.volume_number} Ch ${fr.chapter_number} (L${fr.line_start}-${fr.line_end})</div>
                <div class="row-sub">"${esc(fr.excerpt)}"</div>
              </div>
            </div>
            <div class="row-right"><span class="code-chip">${esc(fr.content_hash)}</span></div>
          </div>
        `
        )
        .join("")}
    </div>
  `;
}

async function loadSchemas() {
  const el = document.getElementById("schemas-list");
  try {
    const data = await api("/api/schema/contract");
    el.innerHTML = `
      <div class="section-header"><span>Active Ontology Contract <span class="count-pill">${esc(data.canon_version)}</span></span></div>
      <div class="list-group">
        ${Object.entries(data.canonical_statuses || {})
          .map(
            ([k, v]) => `
            <div class="list-row">
              <div class="row-left">
                <div class="row-icon icon-INFO">${esc(k)}</div>
                <div>
                  <div class="row-title">Status [${esc(k)}]</div>
                  <div class="row-sub">${esc(v)}</div>
                </div>
              </div>
            </div>
          `
          )
          .join("")}
      </div>
    `;
  } catch {
    el.innerHTML = `<div class="empty-state">Schema contract is served on port 8102 (<code>schema-registry</code>).</div>`;
  }
}

function renderAuditResult(data) {
  const container = document.getElementById("audit-results");
  const report = data.report;
  const badge = report.passed
    ? `<span class="pill pill-C">Passed · 0 Conflicts</span>`
    : `<span class="pill pill-ERROR">${report.conflicts.length} Conflict(s)</span>`;

  const rows = report.conflicts
    .map(
      (c) => `
      <div class="list-row">
        <div class="row-left">
          <div class="row-icon icon-ERROR">!</div>
          <div>
            <div class="row-title">${esc(c.description)}</div>
            <div class="row-sub"><span class="code-chip">${esc(c.conflict_type)}</span> · Dry-run preview (canon.db unchanged)</div>
          </div>
        </div>
        <div class="row-right"><span class="pill pill-ERROR">${esc(c.severity)}</span></div>
      </div>
    `
    )
    .join("");

  container.innerHTML = `
    <div class="section-header">
      <span>Dry-Run Audit Report (${esc(data.extractor)})</span>
      ${badge}
    </div>
    ${rows ? `<div class="list-group">${rows}</div>` : `<div class="empty-state">No contradictions found against established [C] canon.</div>`}
  `;
}

function renderAll() {
  updateCounts();
  renderOverview();
  renderApprovals();
  renderConflicts();
  renderKnowledge();
  renderFragments();
}

function switchView(view) {
  state.activeView = view;
  document.getElementById("breadcrumb").textContent = VIEW_TITLES[view] || view;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${view}`));
  if (view === "schemas") loadSchemas();
}

document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});

document.querySelectorAll(".subtab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".subtab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.factFilter = btn.dataset.filter;
    renderOverview();
  });
});

document.getElementById("search-input").addEventListener("input", (e) => {
  state.search = e.target.value;
  renderOverview();
});

document.getElementById("series-select").addEventListener("change", async (e) => {
  state.currentSeriesId = e.target.value;
  await loadBible();
});

document.getElementById("new-series-toggle").addEventListener("click", () => {
  document.getElementById("new-series-drawer").classList.toggle("hidden");
});
document.getElementById("cancel-series-btn").addEventListener("click", () => {
  document.getElementById("new-series-drawer").classList.add("hidden");
});

document.getElementById("create-series-btn").addEventListener("click", async () => {
  const seriesId = document.getElementById("new-series-id").value.trim();
  const title = document.getElementById("new-series-title").value.trim() || seriesId;
  const plannedVolumes = Number(document.getElementById("new-series-volumes").value) || 1;
  if (!seriesId) return;
  await api("/api/series", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ series_id: seriesId, title, planned_volumes: plannedVolumes }),
  });
  document.getElementById("new-series-drawer").classList.add("hidden");
  await loadSeriesList(seriesId);
});

document.body.addEventListener("click", async (e) => {
  const approveBtn = e.target.closest(".btn-approve");
  if (approveBtn && state.currentSeriesId) {
    await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/promote`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fact_id: approveBtn.dataset.factId, target_status: "C", explicit_human_approval: true }),
    });
    await loadBible();
    return;
  }
  const resolveBtn = e.target.closest(".btn-resolve");
  if (resolveBtn && state.currentSeriesId) {
    await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/conflicts/${encodeURIComponent(resolveBtn.dataset.conflictId)}/resolve`, {
      method: "POST",
    });
    await loadBible();
  }
});

document.getElementById("export-btn").addEventListener("click", async () => {
  if (!state.currentSeriesId) return;
  const md = await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/export`);
  const blob = new Blob([md], { type: "text/markdown" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${state.currentSeriesId}_Unified_Canonical_Reference_Bible.md`;
  a.click();
});

document.getElementById("ingest-btn").addEventListener("click", async () => {
  if (!state.currentSeriesId) return alert("Create or select a series first.");
  const statusEl = document.getElementById("ingest-status");
  statusEl.textContent = "Extracting…";
  try {
    const res = await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/ingest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        artifact_id: document.getElementById("ingest-artifact").value.trim() || "book1_ch1",
        volume_number: Number(document.getElementById("ingest-vol").value) || 1,
        chapter_number: Number(document.getElementById("ingest-ch").value) || 1,
        text: document.getElementById("ingest-text").value,
        audit_only: false,
      }),
    });
    statusEl.textContent = `Saved ${res.saved_fragments} fragment(s), ${res.saved_facts} [P] fact(s), ${res.saved_snapshots} snapshot(s).`;
    await loadBible();
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
  }
});

document.getElementById("audit-btn").addEventListener("click", async () => {
  if (!state.currentSeriesId) return alert("Create or select a series first.");
  const statusEl = document.getElementById("audit-status");
  statusEl.textContent = "Auditing…";
  try {
    const res = await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/ingest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        artifact_id: document.getElementById("audit-artifact").value.trim() || "draft_ch1",
        volume_number: Number(document.getElementById("audit-vol").value) || 2,
        chapter_number: Number(document.getElementById("audit-ch").value) || 1,
        text: document.getElementById("audit-text").value,
        audit_only: true,
      }),
    });
    statusEl.textContent = "Dry-run audit complete.";
    renderAuditResult(res);
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
  }
});

["ingest", "audit"].forEach((prefix) => {
  document.getElementById(`${prefix}-file`).addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (file) document.getElementById(`${prefix}-text`).value = await file.text();
  });
});

checkHealth();
loadSeriesList();

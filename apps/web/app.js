const state = {
  seriesList: [],
  currentSeriesId: null,
  bible: null,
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
    badge.textContent = `canon-api: ${data.status} (${data.canon_version})`;
  } catch {
    badge.textContent = "canon-api: unreachable";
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
    renderBible(null);
    return;
  }

  select.innerHTML = state.seriesList
    .map((s) => `<option value="${esc(s.series_id)}">${esc(s.title)} (${esc(s.series_id)})</option>`)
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
    renderBible(state.bible);
  } catch (err) {
    renderBible(null, err.message);
  }
}

function renderBible(bible, errorMsg = "") {
  const titleEl = document.getElementById("bible-title");
  const metaEl = document.getElementById("bible-meta");
  const factsEl = document.getElementById("facts-container");
  const snapsEl = document.getElementById("snapshots-container");

  if (!bible) {
    titleEl.textContent = "Unified Canonical Reference Bible";
    metaEl.textContent = errorMsg || "Create a series using '+ New Series' to begin.";
    factsEl.innerHTML = `<div class="empty">No series selected.</div>`;
    snapsEl.innerHTML = `<div class="empty">No series selected.</div>`;
    return;
  }

  const s = bible.series;
  titleEl.textContent = `${s.title} — Unified Canonical Reference Bible`;
  metaEl.textContent = `Series ID: ${s.series_id} · Planned Volumes (N): ${s.planned_volumes} · Canon Version: ${s.canon_version}`;

  const fragMap = Object.fromEntries((bible.fragments || []).map((fr) => [fr.fragment_id, fr]));

  if (!bible.facts || bible.facts.length === 0) {
    factsEl.innerHTML = `<div class="empty">No facts extracted yet. Go to "2. Ingest Books 1..N" to upload or paste prose.</div>`;
  } else {
    factsEl.innerHTML = `
      <table>
        <thead>
          <tr><th>Status</th><th>Entity</th><th>Attribute</th><th>Value</th><th>Location</th><th>Action</th></tr>
        </thead>
        <tbody>
          ${bible.facts
            .map((f) => {
              const frag = f.fragment_id ? fragMap[f.fragment_id] : null;
              const quoteHtml = frag
                ? `<div class="quote-box">Vol ${frag.volume_number} Ch ${frag.chapter_number} (L${frag.line_start}-${frag.line_end}): "${esc(frag.excerpt)}"</div>`
                : "";
              const approveBtn =
                f.status !== "C"
                  ? `<button class="btn-approve" data-fact-id="${esc(f.fact_id)}">Approve [P] → [C]</button>`
                  : `<span class="muted">Locked [C]</span>`;
              return `
                <tr>
                  <td><span class="pill pill-${esc(f.status)}">[${esc(f.status)}]</span></td>
                  <td><strong>${esc(f.entity_name)}</strong>${quoteHtml}</td>
                  <td>${esc(f.attribute)}</td>
                  <td>${esc(f.value)}</td>
                  <td>Vol ${f.volume_number} · Ch ${f.chapter_number}${f.timeline_day != null ? ` · Day ${f.timeline_day}` : ""}</td>
                  <td>${approveBtn}</td>
                </tr>
              `;
            })
            .join("")}
        </tbody>
      </table>
    `;
  }

  if (!bible.knowledge_snapshots || bible.knowledge_snapshots.length === 0) {
    snapsEl.innerHTML = `<div class="empty">No knowledge snapshots tracked yet.</div>`;
  } else {
    snapsEl.innerHTML = `
      <table>
        <thead><tr><th>Character</th><th>Topic / Fact</th><th>Level</th><th>Location</th></tr></thead>
        <tbody>
          ${bible.knowledge_snapshots
            .map(
              (k) => `
              <tr>
                <td><strong>${esc(k.character_name || k.perspective)}</strong></td>
                <td>${esc(k.fact_id)}</td>
                <td><span class="pill pill-${k.level === "K" ? "C" : "P"}">${esc(k.level)}</span></td>
                <td>Vol ${k.volume_number} · Ch ${k.chapter_number}</td>
              </tr>
            `
            )
            .join("")}
        </tbody>
      </table>
    `;
  }
}

async function promoteFact(factId) {
  if (!state.currentSeriesId) return;
  await api(`/api/series/${encodeURIComponent(state.currentSeriesId)}/promote`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fact_id: factId, target_status: "C", explicit_human_approval: true }),
  });
  await loadBible();
}

function wireFileInput(fileInputId, textareaId) {
  document.getElementById(fileInputId).addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    document.getElementById(textareaId).value = await file.text();
  });
}

function renderAuditResult(data) {
  const container = document.getElementById("audit-results");
  container.classList.remove("hidden");
  const report = data.report;
  const existingMap = Object.fromEntries((state.bible?.facts || []).map((f) => [f.fact_id, f]));
  const existingFragMap = Object.fromEntries((state.bible?.fragments || []).map((fr) => [fr.fragment_id, fr]));
  const incomingMap = Object.fromEntries((data.extracted_facts || []).map((f) => [f.fact_id, f]));
  const incomingFragMap = Object.fromEntries((data.fragments || []).map((fr) => [fr.fragment_id, fr]));

  const badge = report.passed
    ? `<span class="pill pill-PASS">PASSED — 0 Conflicts</span>`
    : `<span class="pill pill-ERROR">${report.conflicts.length} CONFLICT(S) DETECTED</span>`;

  const conflictsHtml = report.conflicts
    .map((c) => {
      const exFact = c.existing_fact_id ? existingMap[c.existing_fact_id] : null;
      const inFact = c.incoming_fact_id ? incomingMap[c.incoming_fact_id] : null;
      const exFrag = exFact?.fragment_id ? existingFragMap[exFact.fragment_id] : null;
      const inFrag = inFact?.fragment_id ? incomingFragMap[inFact.fragment_id] : null;
      return `
        <div class="conflict-card">
          <div><span class="pill pill-ERROR">${esc(c.conflict_type)}</span> <strong>${esc(c.description)}</strong></div>
          <div class="quote-compare">
            <div class="quote-box"><strong>Established [C] Source:</strong><br/>${exFrag ? esc(exFrag.excerpt) : esc(exFact ? `${exFact.entity_name}.${exFact.attribute} = ${exFact.value}` : "N/A")}</div>
            <div class="quote-box"><strong>New Draft Source:</strong><br/>${inFrag ? esc(inFrag.excerpt) : esc(inFact ? `${inFact.entity_name}.${inFact.attribute} = ${inFact.value}` : "N/A")}</div>
          </div>
        </div>
      `;
    })
    .join("");

  container.innerHTML = `
    <div class="panel-header">
      <h3>Continuity Audit Report (Dry-Run · simulate=true)</h3>
      ${badge}
    </div>
    <p class="muted">${esc(report.summary)} Extractor: <code>${esc(data.extractor)}</code></p>
    ${conflictsHtml || `<div class="empty">No contradictions found against established [C] canon.</div>`}
  `;
}

// Event Wiring
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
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

document.getElementById("refresh-bible-btn").addEventListener("click", loadBible);

document.getElementById("facts-container").addEventListener("click", async (e) => {
  const btn = e.target.closest(".btn-approve");
  if (!btn) return;
  await promoteFact(btn.dataset.factId);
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
    statusEl.textContent = `Saved ${res.saved_fragments} fragment(s), ${res.saved_facts} [P] fact(s), ${res.saved_snapshots} knowledge snapshot(s) via ${res.extractor}.`;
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

wireFileInput("ingest-file", "ingest-text");
wireFileInput("audit-file", "audit-text");

checkHealth();
loadSeriesList();

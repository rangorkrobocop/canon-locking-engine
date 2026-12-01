async function checkHealth() {
  const badge = document.getElementById("health-badge");
  try {
    const res = await fetch("/health");
    const data = await res.json();
    badge.textContent = `canon-api: ${data.status} (${data.canon_version})`;
  } catch (err) {
    badge.textContent = "canon-api: unreachable";
  }
}

async function loadBible() {
  const seriesId = document.getElementById("series-id").value.trim();
  const output = document.getElementById("output");
  if (!seriesId) return;
  output.textContent = "Loading...";
  try {
    const res = await fetch(`/api/series/${encodeURIComponent(seriesId)}/bible`);
    const data = await res.json();
    output.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    output.textContent = `Error: ${err.message}`;
  }
}

document.getElementById("load-btn").addEventListener("click", loadBible);
checkHealth();

const API_BASE = "";          // same origin
let pollingTimer = null;

// ── Slider live updates ──────────────────────────────────────────────────────
document.getElementById("duration").addEventListener("input", e => {
  document.getElementById("duration-val").textContent = e.target.value;
});
document.getElementById("temperature").addEventListener("input", e => {
  document.getElementById("temp-val").textContent = parseFloat(e.target.value).toFixed(1);
});
document.getElementById("cfg_coef").addEventListener("input", e => {
  document.getElementById("cfg-val").textContent = parseFloat(e.target.value).toFixed(1);
});
document.getElementById("prompt").addEventListener("input", e => {
  document.getElementById("char-count").textContent = e.target.value.length;
});

// ── Generation ───────────────────────────────────────────────────────────────
async function generateMusic() {
  const prompt = document.getElementById("prompt").value.trim();
  if (!prompt) { showToast("Please enter a music description.", "error"); return; }

  const style    = document.getElementById("style").value || null;
  const duration = parseFloat(document.getElementById("duration").value);
  const temperature = parseFloat(document.getElementById("temperature").value);
  const cfg_coef    = parseFloat(document.getElementById("cfg_coef").value);

  const btn = document.getElementById("generate-btn");
  btn.disabled = true;
  btn.textContent = "Generating…";

  showResult("pending");

  try {
    const body = { prompt, duration, temperature, cfg_coef };
    if (style) body.style = style;

    const res = await fetch(`${API_BASE}/api/music/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    const data = await res.json();
    pollStatus(data.id, prompt);
  } catch (err) {
    showToast(`Error: ${err.message}`, "error");
    hideResult();
    btn.disabled = false;
    btn.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5,3 19,12 5,21"/></svg> Generate`;
  }
}

async function pollStatus(id, prompt) {
  clearTimeout(pollingTimer);
  try {
    const res = await fetch(`${API_BASE}/api/music/${id}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (data.status === "completed") {
      showPlayer(data, prompt);
      resetBtn();
      loadLibrary();
    } else if (data.status === "failed") {
      showToast(`Generation failed: ${data.error_message}`, "error");
      hideResult();
      resetBtn();
    } else {
      // still pending / processing
      pollingTimer = setTimeout(() => pollStatus(id, prompt), 2000);
    }
  } catch (err) {
    showToast(`Polling error: ${err.message}`, "error");
    hideResult();
    resetBtn();
  }
}

// ── Library ───────────────────────────────────────────────────────────────────
async function loadLibrary() {
  const grid = document.getElementById("library-grid");
  try {
    const res = await fetch(`${API_BASE}/api/music/?per_page=50`);
    const data = await res.json();

    if (!data.items || data.items.length === 0) {
      grid.innerHTML = `<p class="empty-state">No generations yet. Create your first track above!</p>`;
      return;
    }

    grid.innerHTML = data.items.map(item => `
      <div class="library-item" id="lib-${item.id}">
        <div class="lib-prompt">${escapeHtml(item.prompt)}</div>
        <div class="lib-meta">
          <span>${item.style ? item.style.toUpperCase() : "AUTO"} · ${item.duration}s</span>
          <span class="badge badge-${item.status}">${item.status}</span>
        </div>
        <div class="lib-actions">
          ${item.status === "completed" && item.file_url ? `
            <button class="btn btn-play" title="Play" onclick="playInline('${item.file_url}', '${escapeHtml(item.prompt)}')">
              <svg viewBox="0 0 24 24" fill="white" width="16" height="16"><polygon points="5,3 19,12 5,21"/></svg>
            </button>
            <a href="${API_BASE}${item.file_url}" download class="btn btn-outline">↓ WAV</a>
          ` : ""}
          <button class="btn btn-danger" onclick="deleteGeneration('${item.id}')">Delete</button>
        </div>
      </div>
    `).join("");
  } catch (err) {
    grid.innerHTML = `<p class="empty-state" style="color:var(--error)">Failed to load library: ${err.message}</p>`;
  }
}

async function deleteGeneration(id) {
  if (!confirm("Delete this generation?")) return;
  try {
    const res = await fetch(`${API_BASE}/api/music/${id}`, { method: "DELETE" });
    if (res.ok) {
      const el = document.getElementById(`lib-${id}`);
      if (el) el.remove();
      showToast("Deleted.", "success");
    } else {
      showToast("Delete failed.", "error");
    }
  } catch {
    showToast("Network error.", "error");
  }
}

function playInline(url, prompt) {
  showResult("completed");
  const audio = document.getElementById("audio-player");
  audio.src = `${API_BASE}${url}`;
  audio.play();
  document.getElementById("player-prompt").textContent = prompt;
  document.getElementById("download-link").href = `${API_BASE}${url}`;
  document.getElementById("result-area").scrollIntoView({ behavior: "smooth" });
}

// ── UI helpers ────────────────────────────────────────────────────────────────
function showResult(status) {
  const area = document.getElementById("result-area");
  area.classList.remove("hidden");
  document.getElementById("status-section").classList.remove("hidden");
  document.getElementById("player-section").classList.add("hidden");
  document.getElementById("status-text").textContent =
    status === "pending" ? "Submitting request…" : "Generating your music…";
}

function hideResult() {
  document.getElementById("result-area").classList.add("hidden");
}

function showPlayer(data, prompt) {
  document.getElementById("status-section").classList.add("hidden");
  const ps = document.getElementById("player-section");
  ps.classList.remove("hidden");

  const audio = document.getElementById("audio-player");
  audio.src = `${API_BASE}${data.file_url}`;
  audio.play();

  document.getElementById("player-prompt").textContent = prompt;
  document.getElementById("download-link").href = `${API_BASE}${data.file_url}`;
  showToast("Music generated successfully!", "success");
}

function resetBtn() {
  const btn = document.getElementById("generate-btn");
  btn.disabled = false;
  btn.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5,3 19,12 5,21"/></svg> Generate`;
}

let toastTimer;
function showToast(msg, type = "info") {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.className = `toast ${type}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.add("hidden"), 4000);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ── Init ──────────────────────────────────────────────────────────────────────
loadLibrary();

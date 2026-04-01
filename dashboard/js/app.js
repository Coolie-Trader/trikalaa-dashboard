/**
 * app.js – Main bootstrap for Trikalaa Dashboard.
 * Wires up all modules, controls, and connection polling.
 */

const POLL_STATUS_MS = 10_000;

// ── Status / Connection ────────────────────────────────────────────────────

async function _updateStatus() {
  const badge = document.getElementById("connection-badge");
  const label = document.getElementById("connection-label");
  const modeTag = document.getElementById("mode-tag");
  const demoBanner = document.getElementById("demo-banner");

  try {
    const s = await API.status();

    if (s.demo_mode) {
      badge.className = "badge badge-demo";
      label.textContent = "DEMO";
      modeTag.className = "mode-tag demo";
      modeTag.textContent = "DEMO";
      if (demoBanner) demoBanner.classList.remove("hidden");

      // Auto-attempt login button
      const loginBtn = document.getElementById("login-btn");
      if (loginBtn) loginBtn.style.display = "none";
    } else if (s.logged_in) {
      badge.className = "badge badge-live";
      label.textContent = "LIVE";
      modeTag.className = "mode-tag live";
      modeTag.textContent = "LIVE";
      if (demoBanner) demoBanner.classList.add("hidden");
    } else {
      badge.className = "badge badge-offline";
      label.textContent = "Offline";
      // Try to auto-login
      API.login().catch(() => {});
    }
  } catch {
    badge.className = "badge badge-offline";
    label.textContent = "Proxy down";
    document.getElementById("status-message").textContent =
      "⚠ Flask proxy not reachable — run: python proxy/app.py";
  }
}

// ── Timeframe selector ─────────────────────────────────────────────────────

function _initTimeframe() {
  document.getElementById("tf-selector")?.addEventListener("click", e => {
    const btn = e.target.closest(".tf-btn");
    if (!btn) return;
    document.querySelectorAll(".tf-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
  });
}

// ── Threshold slider ───────────────────────────────────────────────────────

function _initThreshold() {
  const slider = document.getElementById("threshold-slider");
  const display = document.getElementById("threshold-value");
  slider?.addEventListener("input", () => {
    display.textContent = parseFloat(slider.value).toFixed(1) + "×";
  });
}

// ── Auto-refresh toggle ───────────────────────────────────────────────────

function _initAutoRefresh() {
  const chk = document.getElementById("auto-refresh");
  chk?.addEventListener("change", () => {
    if (chk.checked) Scanner_startAutoRefresh();
    else             Scanner_stopAutoRefresh();
  });
}

// ── Dismiss demo banner ────────────────────────────────────────────────────

function _initDismissBanner() {
  document.getElementById("dismiss-demo")?.addEventListener("click", () => {
    document.getElementById("demo-banner")?.classList.add("hidden");
  });
}

// ── Scan button ────────────────────────────────────────────────────────────

function _initScanBtn() {
  document.getElementById("scan-btn")?.addEventListener("click", Scanner_run);
}

// ── Bootstrap ─────────────────────────────────────────────────────────────

async function _boot() {
  // Init UI modules
  Scanner_initSortHeaders();
  Charts_init();
  await Watchlist_init();

  // Wire controls
  _initTimeframe();
  _initThreshold();
  _initAutoRefresh();
  _initDismissBanner();
  _initScanBtn();

  // Check proxy connection
  await _updateStatus();
  setInterval(_updateStatus, POLL_STATUS_MS);

  // Run initial scan
  await Scanner_run();

  // Start auto-refresh
  const autoRefresh = document.getElementById("auto-refresh");
  if (autoRefresh?.checked) Scanner_startAutoRefresh();
}

document.addEventListener("DOMContentLoaded", _boot);

/**
 * scanner.js – Polls the proxy /api/scan endpoint and renders the spike table.
 */

let _scanResults  = [];
let _sortCol      = "spike_ratio";
let _sortDir      = -1;  // -1 = desc, 1 = asc
let _selectedSym  = null;
let _refreshTimer = null;
const REFRESH_MS  = 30_000;

function _fmtVol(n) {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(2) + "M";
  if (n >= 1_000)     return (n / 1_000).toFixed(1) + "K";
  return String(n);
}

function _fmtLtp(n) { return "₹" + Number(n).toFixed(2); }

function _spikeClass(ratio) {
  if (ratio >= 5) return "spike-red";
  if (ratio >= 3) return "spike-amber";
  return "spike-normal";
}

function _renderTable() {
  const tbody = document.getElementById("scan-tbody");
  document.getElementById("result-count").textContent = _scanResults.length;

  if (!_scanResults.length) {
    tbody.innerHTML = `
      <tr class="placeholder-row">
        <td colspan="6">
          <div class="empty-state">
            <span class="empty-icon">✅</span>
            <p>No volume spikes detected at current threshold</p>
          </div>
        </td>
      </tr>`;
    return;
  }

  const sorted = [..._scanResults].sort((a, b) => {
    const av = a[_sortCol]; const bv = b[_sortCol];
    if (typeof av === "string") return _sortDir * av.localeCompare(bv);
    return _sortDir * (bv - av);
  });

  tbody.innerHTML = sorted.map(r => {
    const cls      = _spikeClass(r.spike_ratio);
    const chgCls   = r.change_pct >= 0 ? "pos" : "neg";
    const chgSign  = r.change_pct >= 0 ? "+" : "";
    const barW     = Math.min(100, (r.spike_ratio / 10) * 100).toFixed(1);
    const selected = r.symbol === _selectedSym ? "selected" : "";
    return `
    <tr class="${cls} ${selected}" data-symbol="${r.symbol}" data-row>
      <td><span class="sym-badge">${r.symbol}</span></td>
      <td class="vol-num">${_fmtLtp(r.ltp)}</td>
      <td class="vol-num ${chgCls}">${chgSign}${r.change_pct.toFixed(2)}%</td>
      <td class="vol-num">${_fmtVol(r.volume)}</td>
      <td class="vol-num">${_fmtVol(r.avg_volume)}</td>
      <td>
        <div class="ratio-cell">
          <div class="ratio-bar"><div class="ratio-fill" style="width:${barW}%"></div></div>
          <span class="ratio-val">${r.spike_ratio.toFixed(2)}×</span>
        </div>
      </td>
    </tr>`;
  }).join("");

  // Row click → chart
  tbody.querySelectorAll("[data-row]").forEach(row => {
    row.addEventListener("click", () => {
      const sym = row.dataset.symbol;
      _selectedSym = sym;
      // Highlight
      tbody.querySelectorAll("[data-row]").forEach(r => r.classList.remove("selected"));
      row.classList.add("selected");
      // Load chart
      const info = _scanResults.find(r => r.symbol === sym);
      Charts_load(sym, _getCurrentInterval(), info);
    });
  });
}

function _getCurrentInterval() {
  return document.querySelector(".tf-btn.active")?.dataset.tf || "5m";
}

function _getCurrentThreshold() {
  return parseFloat(document.getElementById("threshold-slider")?.value || 2);
}

async function Scanner_run() {
  const btn = document.getElementById("scan-btn");
  const overlay = document.getElementById("scanning-overlay");

  btn?.classList.add("scanning");
  overlay?.classList.remove("hidden");
  document.getElementById("status-message").textContent = "Scanning…";

  try {
    const interval  = _getCurrentInterval();
    const threshold = _getCurrentThreshold();
    const resp      = await API.scan(interval, threshold);
    _scanResults    = resp.results || [];

    // Update meta labels
    document.getElementById("scan-interval-label").textContent  = resp.interval || interval;
    document.getElementById("scan-threshold-label").textContent = `≥ ${threshold.toFixed(1)}×`;
    document.getElementById("scan-symbol-count").textContent    = `${resp.count || _scanResults.length} spikes`;

    _renderTable();

    const now = new Date().toLocaleTimeString("en-IN");
    document.getElementById("last-scan-time").textContent   = now;
    document.getElementById("status-message").textContent   =
      `Last scan: ${now} — ${_scanResults.length} spike(s) found`;
  } catch (e) {
    console.error("Scan error:", e);
    document.getElementById("status-message").textContent = "Scan failed: " + e.message;
  } finally {
    btn?.classList.remove("scanning");
    overlay?.classList.add("hidden");
  }
}

function Scanner_startAutoRefresh() {
  Scanner_stopAutoRefresh();
  _refreshTimer = setInterval(Scanner_run, REFRESH_MS);
}

function Scanner_stopAutoRefresh() {
  if (_refreshTimer) { clearInterval(_refreshTimer); _refreshTimer = null; }
}

function Scanner_initSortHeaders() {
  document.querySelectorAll(".scan-table th.sortable").forEach(th => {
    th.addEventListener("click", () => {
      const col = th.dataset.col;
      if (_sortCol === col) {
        _sortDir *= -1;
        th.querySelector(".sort-icon").textContent = _sortDir === -1 ? "↓" : "↑";
      } else {
        document.querySelectorAll(".scan-table th").forEach(h => {
          h.classList.remove("active");
          const ic = h.querySelector(".sort-icon");
          if (ic) ic.textContent = "↕";
        });
        _sortCol = col;
        _sortDir = -1;
        th.classList.add("active");
        th.querySelector(".sort-icon").textContent = "↓";
      }
      _renderTable();
    });
  });
}

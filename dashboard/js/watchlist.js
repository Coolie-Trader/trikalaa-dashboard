/**
 * watchlist.js – Loads and manages the symbol watchlist in the left panel.
 * Supports cap-tab switching (Large / Mid / Small / Custom) and add/remove.
 */

let _watchlistData = {};        // { large_cap:[], mid_cap:[], small_cap:[], custom:[] }
let _activeTab     = "large_cap";

function _labelForTab(tab) {
  return { large_cap: "Large Cap", mid_cap: "Mid Cap", small_cap: "Small Cap", custom: "Custom" }[tab] || tab;
}

function _renderSymbols() {
  const list    = document.getElementById("symbol-list");
  const symbols = _watchlistData[_activeTab] || [];

  if (!symbols.length) {
    list.innerHTML = `<div class="empty-state" style="padding:24px 0;font-size:11px;">
      No symbols in ${_labelForTab(_activeTab)}
    </div>`;
    return;
  }

  list.innerHTML = symbols.map(sym => `
    <div class="symbol-item" data-sym="${sym}" role="listitem">
      <span>${sym}</span>
      ${_activeTab === "custom" ? `<button class="symbol-remove" data-rm="${sym}" title="Remove">✕</button>` : ""}
    </div>`
  ).join("");

  // Remove-button handlers (custom tab only)
  list.querySelectorAll("[data-rm]").forEach(btn => {
    btn.addEventListener("click", async e => {
      e.stopPropagation();
      const sym = btn.dataset.rm;
      try {
        await API.removeSymbol(sym);
        await Watchlist_refresh();
      } catch (err) {
        console.error("Remove failed:", err);
      }
    });
  });
}

function Watchlist_setActiveTab(tab) {
  _activeTab = tab;
  document.querySelectorAll(".cap-tab").forEach(b =>
    b.classList.toggle("active", b.dataset.cap === tab)
  );
  _renderSymbols();
}

async function Watchlist_refresh() {
  try {
    _watchlistData = await API.getWatchlist();
    _renderSymbols();
  } catch (e) {
    console.warn("Watchlist fetch error:", e);
  }
}

async function Watchlist_init() {
  // Cap tab clicks
  document.querySelectorAll(".cap-tab").forEach(btn => {
    btn.addEventListener("click", () => Watchlist_setActiveTab(btn.dataset.cap));
  });

  // Add symbol
  const input  = document.getElementById("add-symbol-input");
  const addBtn = document.getElementById("add-symbol-btn");

  async function _doAdd() {
    const sym = input.value.trim().toUpperCase();
    if (!sym) return;
    try {
      const res = await API.addSymbol(sym);
      if (res.success) {
        input.value = "";
        // Switch to custom tab to show the new symbol
        Watchlist_setActiveTab("custom");
        await Watchlist_refresh();
      } else {
        input.style.borderColor = "var(--red)";
        setTimeout(() => { input.style.borderColor = ""; }, 1200);
      }
    } catch (e) {
      console.error("Add symbol error:", e);
    }
  }

  addBtn.addEventListener("click", _doAdd);
  input.addEventListener("keydown", e => { if (e.key === "Enter") _doAdd(); });

  await Watchlist_refresh();
}

/**
 * api.js – Thin fetch wrapper for the Flask proxy.
 * All calls go to http://localhost:5000
 */
const API_BASE = "http://localhost:5000";

async function _json(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error || res.statusText);
  }
  return res.json();
}

/** GET /api/status */
const API = {
  status() {
    return _json("/api/status");
  },

  /** POST /api/login */
  login() {
    return _json("/api/login", { method: "POST" });
  },

  /**
   * GET /api/scan
   * @param {string} interval  e.g. '5m'
   * @param {number} threshold e.g. 2.0
   */
  scan(interval = "5m", threshold = 2.0) {
    return _json(`/api/scan?interval=${interval}&threshold=${threshold}`);
  },

  /**
   * GET /api/history
   * @param {string} symbol
   * @param {string} interval
   * @param {number} days
   */
  history(symbol, interval = "5m", days = 1) {
    return _json(`/api/history?symbol=${symbol}&interval=${interval}&days=${days}`);
  },

  /** GET /api/quote */
  quote(symbol) {
    return _json(`/api/quote?symbol=${symbol}`);
  },

  /** GET /api/watchlist */
  getWatchlist() {
    return _json("/api/watchlist");
  },

  /** POST /api/watchlist { symbol } */
  addSymbol(symbol) {
    return _json("/api/watchlist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol }),
    });
  },

  /** DELETE /api/watchlist/:symbol */
  removeSymbol(symbol) {
    return _json(`/api/watchlist/${symbol}`, { method: "DELETE" });
  },
};

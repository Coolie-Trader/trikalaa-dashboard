"""
watchlist.py – Manages the symbol watchlist with Large/Mid/Small Cap presets.
Persists custom additions to watchlist.json in the proxy directory.
"""
import json
import os

WATCHLIST_FILE = os.path.join(os.path.dirname(__file__), "watchlist.json")

# ── Default NSE Symbol Lists ──────────────────────────────────────────────────

LARGE_CAP = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "HINDUNILVR", "SBIN", "BAJFINANCE", "BHARTIARTL", "KOTAKBANK",
    "LT", "AXISBANK", "ASIANPAINT", "MARUTI", "SUNPHARMA",
    "TITAN", "ULTRACEMCO", "NESTLEIND", "WIPRO", "HCLTECH",
    "POWERGRID", "NTPC", "ONGC", "TECHM", "DIVISLAB",
]

MID_CAP = [
    "PERSISTENT", "MPHASIS", "COFORGE", "LTTS", "KPITTECH",
    "TRENT", "VOLTAS", "CROMPTON", "POLYCAB", "HAVELLS",
    "ALKEM", "TORNTPHARM", "JUBLFOOD", "DMART", "INDIAMART",
    "PAGEIND", "SYNGENE", "ASTRAZEN", "METROPOLIS", "LALPATHLAB",
]

SMALL_CAP = [
    "TANLA", "MASTEK", "ROUTE", "LATENTVIEW", "XCHANGING",
    "REDINGTON", "CAMS", "CDSL", "BSE", "MCX",
    "NUVAMA", "360ONE", "IIFLWAM", "ANGELONE", "MOTILALOFS",
    "RATEGAIN", "BIKAJI", "SAPPHIRE", "WESTLIFE", "SPECIALITY",
]

ALL_DEFAULTS = {
    "large_cap": LARGE_CAP,
    "mid_cap":   MID_CAP,
    "small_cap": SMALL_CAP,
}

# ── Persistence ────────────────────────────────────────────────────────────────

def _load_custom() -> list:
    """Load user-added custom symbols from watchlist.json."""
    if not os.path.exists(WATCHLIST_FILE):
        return []
    with open(WATCHLIST_FILE, "r") as f:
        data = json.load(f)
    return data.get("custom", [])


def _save_custom(custom: list):
    """Persist the custom symbol list."""
    with open(WATCHLIST_FILE, "w") as f:
        json.dump({"custom": custom}, f, indent=2)


def get_watchlist() -> dict:
    """Return the full watchlist: presets + custom."""
    return {**ALL_DEFAULTS, "custom": _load_custom()}


def get_all_symbols() -> list:
    """Flat list of all unique symbols across all categories."""
    wl = get_watchlist()
    seen = set()
    result = []
    for symbols in wl.values():
        for s in symbols:
            if s not in seen:
                seen.add(s)
                result.append(s)
    return result


def add_symbol(symbol: str) -> dict:
    """Add a symbol to the custom list."""
    symbol = symbol.strip().upper()
    custom = _load_custom()
    if symbol not in custom:
        custom.append(symbol)
        _save_custom(custom)
        return {"success": True, "message": f"{symbol} added"}
    return {"success": False, "message": f"{symbol} already in watchlist"}


def remove_symbol(symbol: str) -> dict:
    """Remove a symbol from the custom list (presets cannot be removed)."""
    symbol = symbol.strip().upper()
    custom = _load_custom()
    if symbol in custom:
        custom.remove(symbol)
        _save_custom(custom)
        return {"success": True, "message": f"{symbol} removed"}
    # Also allow removing from ALL_DEFAULTS by tracking exclusions — optional future feature
    return {"success": False, "message": f"{symbol} not found in custom list"}

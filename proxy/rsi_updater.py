"""
rsi_updater.py — Periodic RSI calculator for the Trikalaa Scanner.

Reads the watchlist from watchlist.json, fetches OHLCV candles for each
symbol (via the local proxy or Angel One directly), computes RSI-14,
MACD, Bollinger Bands and VWAP, then writes the results to
rsi_snapshot.json in the proxy directory.

Usage
-----
    # One-shot (useful for cron / Task Scheduler):
    python rsi_updater.py

    # Daemon mode — runs every N seconds:
    python rsi_updater.py --daemon --interval 60

    # Point at a different watchlist file:
    python rsi_updater.py --watchlist /path/to/watchlist.json

    # Point at a running proxy instead of calling Angel One directly:
    python rsi_updater.py --proxy http://localhost:5000

The output file (rsi_snapshot.json) is consumed by the dashboard frontend
and by the Flask proxy to enrich scan results with indicator data.
"""

import argparse
import json
import logging
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta

# ── Optional import: requests (used for proxy mode) ─────────────────────────
try:
    import requests as _requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger("rsi_updater")

# ── Paths ────────────────────────────────────────────────────────────────────
_HERE             = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WATCHLIST = os.path.join(_HERE, "watchlist.json")
DEFAULT_OUTPUT    = os.path.join(_HERE, "rsi_snapshot.json")

# ════════════════════════════════════════════════════════════════════════════
#  INDICATOR MATH
# ════════════════════════════════════════════════════════════════════════════

def calc_rsi(closes: list[float], period: int = 14) -> float | None:
    """Wilder RSI.  Returns None if not enough data."""
    if len(closes) < period + 1:
        return None
    gains, losses = 0.0, 0.0
    for i in range(1, period + 1):
        diff = closes[i] - closes[i - 1]
        if diff > 0:
            gains += diff
        else:
            losses -= diff
    avg_gain = gains / period
    avg_loss = losses / period
    for i in range(period + 1, len(closes)):
        diff = closes[i] - closes[i - 1]
        g = diff if diff > 0 else 0.0
        l = -diff if diff < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - 100 / (1 + rs), 2)


def calc_ema(data: list[float], period: int) -> list[float | None]:
    """Exponential moving average.  Returns list len == len(data)."""
    result: list[float | None] = [None] * len(data)
    if len(data) < period:
        return result
    k = 2 / (period + 1)
    seed = sum(data[:period]) / period
    result[period - 1] = seed
    ema = seed
    for i in range(period, len(data)):
        ema = data[i] * k + ema * (1 - k)
        result[i] = round(ema, 4)
    return result


def calc_macd(closes: list[float]) -> dict:
    """MACD(12,26,9).  Returns dict with macd, signal, hist (all float or None)."""
    if len(closes) < 27:
        return {"macd": None, "signal": None, "hist": None}
    ema12 = calc_ema(closes, 12)
    ema26 = calc_ema(closes, 26)
    macd_line = [
        round(e12 - e26, 4)
        for e12, e26 in zip(ema12, ema26)
        if e12 is not None and e26 is not None
    ]
    if len(macd_line) < 9:
        return {"macd": None, "signal": None, "hist": None}
    sig_line = calc_ema(macd_line, 9)
    macd_val  = macd_line[-1]
    sig_val   = sig_line[-1]
    hist      = round(macd_val - sig_val, 4) if sig_val is not None else None
    return {"macd": macd_val, "signal": sig_val, "hist": hist}


def calc_bollinger(closes: list[float], period: int = 20, mult: float = 2.0) -> dict:
    """Bollinger Bands.  Returns upper, mid, lower, pct_b (all float or None)."""
    if len(closes) < period:
        return {"upper": None, "mid": None, "lower": None, "pct_b": None}
    window = closes[-period:]
    mean = sum(window) / period
    variance = sum((x - mean) ** 2 for x in window) / period
    std = math.sqrt(variance)
    upper = round(mean + mult * std, 2)
    lower = round(mean - mult * std, 2)
    last  = closes[-1]
    pct_b = round((last - lower) / (upper - lower) * 100, 1) if upper != lower else 50.0
    return {"upper": upper, "mid": round(mean, 2), "lower": lower, "pct_b": pct_b}


def calc_vwap(candles: list[dict]) -> float | None:
    """VWAP from today's candles [{open,high,low,close,volume}]."""
    total_tp_vol = 0.0
    total_vol    = 0.0
    for c in candles:
        tp = (c.get("high", 0) + c.get("low", 0) + c.get("close", 0)) / 3
        v  = c.get("volume", 0)
        total_tp_vol += tp * v
        total_vol    += v
    if total_vol == 0:
        return None
    return round(total_tp_vol / total_vol, 2)


def calc_atr(candles: list[dict], period: int = 14) -> float | None:
    """Average True Range."""
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        h = candles[i].get("high", 0)
        l = candles[i].get("low", 0)
        pc = candles[i - 1].get("close", 0)
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    atr_slice = trs[-period:]
    return round(sum(atr_slice) / len(atr_slice), 2)


# ════════════════════════════════════════════════════════════════════════════
#  CANDLE SOURCE (proxy HTTP  OR  demo/mock)
# ════════════════════════════════════════════════════════════════════════════

def fetch_candles_proxy(symbol: str, proxy_url: str, interval: str = "5m") -> list[dict]:
    """
    Fetch candles from the running Flask proxy.
    GET /api/history?symbol=RELIANCE&interval=5m&days=3
    """
    if not _HAS_REQUESTS:
        raise RuntimeError("Install `requests` to use proxy mode: pip install requests")
    url = f"{proxy_url.rstrip('/')}/api/history"
    params = {"symbol": symbol, "interval": interval, "days": 3}
    r = _requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("candles", data.get("data", []))
    return []


def generate_mock_candles(symbol: str, n: int = 100) -> list[dict]:
    """Deterministic(-ish) synthetic OHLCV candle list for demo mode."""
    seed = sum(ord(c) for c in symbol)
    rng  = random.Random(seed + int(time.time() // 3600))   # changes once per hour
    price = 200 + rng.random() * 3000
    candles = []
    for _ in range(n):
        chg      = (rng.random() * 2 - 0.9) / 100
        o        = round(price, 2)
        c        = round(price * (1 + chg), 2)
        h        = round(max(o, c) * (1 + rng.random() * 0.006), 2)
        l        = round(min(o, c) * (1 - rng.random() * 0.006), 2)
        vol      = int(50_000 + rng.random() * 500_000)
        candles.append({"open": o, "high": h, "low": l, "close": c, "volume": vol})
        price = c
    return candles


# ════════════════════════════════════════════════════════════════════════════
#  CORE UPDATE LOGIC
# ════════════════════════════════════════════════════════════════════════════

def load_watchlist(path: str) -> list[dict]:
    """Return flat list of {symbol, token, avg_vol, sector} from watchlist.json."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    items = []
    skip_keys = {"meta", "custom"}
    for key, entries in data.items():
        if key in skip_keys:
            continue
        if not isinstance(entries, list):
            continue
        for e in entries:
            if isinstance(e, str):
                items.append({"symbol": e, "token": "", "avg_vol": 0, "sector": key})
            elif isinstance(e, dict) and "symbol" in e:
                items.append({
                    "symbol":  e["symbol"],
                    "token":   e.get("token", ""),
                    "avg_vol": e.get("avg_vol", 0),
                    "sector":  e.get("sector", key),
                })
    # Include custom additions
    for sym in data.get("custom", []):
        items.append({"symbol": sym, "token": "", "avg_vol": 0, "sector": "custom"})
    return items


def compute_indicators_for_symbol(
    sym_info: dict,
    proxy_url: str | None = None,
    interval: str = "5m",
) -> dict:
    """Fetch candles and compute all indicators for one symbol."""
    symbol = sym_info["symbol"]

    # ── Fetch candles ────────────────────────────────────────────────────
    candles: list[dict] = []
    source  = "mock"
    if proxy_url:
        try:
            candles = fetch_candles_proxy(symbol, proxy_url, interval)
            source  = "proxy"
        except Exception as exc:
            log.warning("  %-14s  proxy fetch failed (%s) → using mock", symbol, exc)
    if not candles:
        candles = generate_mock_candles(symbol, n=100)

    # ── Extract series ───────────────────────────────────────────────────
    closes = [c["close"] for c in candles]

    # ── Indicators ───────────────────────────────────────────────────────
    rsi    = calc_rsi(closes)
    macd   = calc_macd(closes)
    bb     = calc_bollinger(closes)
    vwap   = calc_vwap(candles)
    atr    = calc_atr(candles)
    ltp    = closes[-1] if closes else 0.0
    prev   = closes[-2]  if len(closes) >= 2 else ltp
    chg    = round((ltp - prev) / prev * 100, 2) if prev else 0.0

    # ── Volume stats ─────────────────────────────────────────────────────
    vols       = [c["volume"] for c in candles]
    cur_vol    = vols[-1] if vols else 0
    avg_vol_wl = sym_info.get("avg_vol", 0)
    avg_vol_calc = int(sum(vols[-20:]) / len(vols[-20:])) if len(vols) >= 20 else 0
    avg_vol    = avg_vol_wl if avg_vol_wl > 0 else avg_vol_calc or 1
    spike_mult = round(cur_vol / avg_vol, 2) if avg_vol > 0 else 1.0

    # ── Simulated order-book pressure ────────────────────────────────────
    buy_pct  = int(50 + (chg / (abs(chg) + 0.01)) * (10 + abs(chg) * 3))
    buy_pct  = max(20, min(80, buy_pct))
    sell_pct = 100 - buy_pct

    return {
        "symbol":    symbol,
        "token":     sym_info.get("token", ""),
        "sector":    sym_info.get("sector", ""),
        "ltp":       round(ltp, 2),
        "chg_pct":   chg,
        "cur_vol":   cur_vol,
        "avg_vol":   avg_vol,
        "spike_mult":spike_mult,
        "buy_pct":   buy_pct,
        "sell_pct":  sell_pct,
        "rsi":       rsi,
        "macd":      macd,
        "bb":        bb,
        "vwap":      vwap,
        "atr":       atr,
        "source":    source,
        "candle_count": len(candles),
        "interval":  interval,
    }


def run_update(
    watchlist_path: str,
    output_path: str,
    proxy_url: str | None,
    interval: str = "5m",
) -> int:
    """Compute indicators for all watchlist symbols and write rsi_snapshot.json."""
    symbols = load_watchlist(watchlist_path)
    log.info("Loaded %d symbols from %s", len(symbols), watchlist_path)

    snapshot: dict[str, dict] = {}
    errors = 0
    for i, sym_info in enumerate(symbols, 1):
        symbol = sym_info["symbol"]
        log.info("[%2d/%d]  Computing: %s", i, len(symbols), symbol)
        try:
            result = compute_indicators_for_symbol(sym_info, proxy_url, interval)
            snapshot[symbol] = result
            rsi_str   = f"{result['rsi']:.1f}" if result["rsi"] is not None else "n/a"
            macd_hist = result["macd"].get("hist")
            macd_str  = f"{macd_hist:+.3f}" if macd_hist is not None else "n/a"
            log.info(
                "  ✓ %-14s  LTP=%-8.2f  RSI=%-6s  MACD=%s  Vol×%-5.1f",
                symbol, result["ltp"], rsi_str, macd_str, result["spike_mult"],
            )
        except Exception as exc:
            log.error("  ✗ %-14s  ERROR: %s", symbol, exc)
            errors += 1

    output = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "symbol_count": len(snapshot),
        "interval":     interval,
        "proxy_used":   proxy_url or "none (mock/demo)",
        "symbols":      snapshot,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    log.info(
        "Snapshot written → %s  (%d symbols, %d errors)",
        output_path, len(snapshot), errors,
    )
    return errors


# ════════════════════════════════════════════════════════════════════════════
#  CLI ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Trikalaa RSI Updater — computes RSI, MACD, BB, VWAP for all watchlist symbols."
    )
    parser.add_argument(
        "--watchlist", default=DEFAULT_WATCHLIST,
        help=f"Path to watchlist.json (default: {DEFAULT_WATCHLIST})"
    )
    parser.add_argument(
        "--output", default=DEFAULT_OUTPUT,
        help=f"Path to write rsi_snapshot.json (default: {DEFAULT_OUTPUT})"
    )
    parser.add_argument(
        "--proxy", default=None, metavar="URL",
        help="Proxy base URL, e.g. http://localhost:5000. Omit for demo/mock mode."
    )
    parser.add_argument(
        "--interval", default="5m",
        choices=["1m", "5m", "15m", "30m", "1hr", "4hr", "1day"],
        help="Candle interval for indicator calculations (default: 5m)"
    )
    parser.add_argument(
        "--daemon", action="store_true",
        help="Run continuously (daemon mode)."
    )
    parser.add_argument(
        "--refresh", type=int, default=60, metavar="SECONDS",
        help="Refresh interval in daemon mode (default: 60 s)"
    )
    args = parser.parse_args()

    log.info("=" * 62)
    log.info("  Trikalaa RSI Updater")
    log.info("  Watchlist : %s", args.watchlist)
    log.info("  Output    : %s", args.output)
    log.info("  Proxy     : %s", args.proxy or "demo/mock mode")
    log.info("  Interval  : %s", args.interval)
    log.info("  Daemon    : %s%s",
             args.daemon,
             f"  (every {args.refresh}s)" if args.daemon else "")
    log.info("=" * 62)

    if not os.path.isfile(args.watchlist):
        log.error("Watchlist file not found: %s", args.watchlist)
        sys.exit(1)

    if args.daemon:
        run = 0
        while True:
            run += 1
            log.info("─── Run #%d ───────────────────────────────────────────", run)
            try:
                run_update(args.watchlist, args.output, args.proxy, args.interval)
            except Exception as exc:
                log.error("Run #%d failed: %s", run, exc)
            log.info("Sleeping %d s …", args.refresh)
            time.sleep(args.refresh)
    else:
        errors = run_update(args.watchlist, args.output, args.proxy, args.interval)
        sys.exit(0 if errors == 0 else 1)


if __name__ == "__main__":
    main()

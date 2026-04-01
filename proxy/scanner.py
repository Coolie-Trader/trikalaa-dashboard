"""
scanner.py – Volume spike detection logic.
Compares the latest bar's volume against an N-bar moving average.
"""
import logging
from config import DEFAULT_LOOKBACK, DEFAULT_THRESHOLD

logger = logging.getLogger(__name__)


def detect_spikes(candles: list, threshold: float = DEFAULT_THRESHOLD,
                  lookback: int = DEFAULT_LOOKBACK) -> dict:
    """
    Given a list of OHLCV candle dicts, determine if the latest bar is a volume spike.

    Args:
        candles:   List of dicts with at least a 'volume' key.
        threshold: Spike ratio multiplier (e.g. 2.0 = 2× average).
        lookback:  Number of previous bars to compute the rolling average.

    Returns:
        dict with keys: has_spike, spike_ratio, current_volume, avg_volume, latest_candle
    """
    if len(candles) < 2:
        return {"has_spike": False, "spike_ratio": 0, "current_volume": 0, "avg_volume": 0}

    latest = candles[-1]
    history = candles[-(lookback + 1):-1]  # Up to `lookback` bars before the latest

    if not history:
        return {"has_spike": False, "spike_ratio": 0, "current_volume": 0, "avg_volume": 0}

    avg_vol = sum(c["volume"] for c in history) / len(history)
    cur_vol = latest["volume"]
    ratio   = round(cur_vol / avg_vol, 2) if avg_vol > 0 else 0

    return {
        "has_spike":      ratio >= threshold,
        "spike_ratio":    ratio,
        "current_volume": cur_vol,
        "avg_volume":     int(avg_vol),
        "latest_candle":  latest,
    }


def run_scan(symbols: list, interval: str = "5m",
             threshold: float = DEFAULT_THRESHOLD,
             lookback: int = DEFAULT_LOOKBACK,
             get_candles_fn=None) -> list:
    """
    Scan a list of symbols for volume spikes.

    Args:
        symbols:        List of NSE symbol strings.
        interval:       Candle interval key e.g. '5m'.
        threshold:      Minimum spike ratio to include in results.
        lookback:       Bars for average volume computation.
        get_candles_fn: Callable(symbol, interval) → list of candle dicts.

    Returns:
        Sorted list of spike result dicts (highest ratio first).
    """
    results = []
    for sym in symbols:
        try:
            candles = get_candles_fn(sym, interval)
            if not candles:
                logger.debug("No candles for %s", sym)
                continue

            spike_info = detect_spikes(candles, threshold, lookback)
            if not spike_info["has_spike"]:
                continue

            lc = spike_info["latest_candle"]
            prev_close = candles[-2]["close"] if len(candles) >= 2 else lc["close"]
            ltp = lc["close"]
            change_pct = round((ltp - prev_close) / prev_close * 100, 2) if prev_close else 0

            results.append({
                "symbol":      sym,
                "ltp":         ltp,
                "change_pct":  change_pct,
                "volume":      spike_info["current_volume"],
                "avg_volume":  spike_info["avg_volume"],
                "spike_ratio": spike_info["spike_ratio"],
                "interval":    interval,
                "demo":        False,
            })
        except Exception as e:
            logger.warning("Scan error for %s: %s", sym, e)

    results.sort(key=lambda x: x["spike_ratio"], reverse=True)
    return results

"""
mock_data.py – Generates realistic demo OHLCV data for all watchlist symbols.
Auto-used when Angel One credentials are not configured (DEMO_MODE=True).
"""
import random
import math
from datetime import datetime, timedelta

# Seed prices for realistic mock data per symbol
SEED_PRICES = {
    # Large Cap
    "RELIANCE": 2850, "TCS": 3900, "HDFCBANK": 1620, "INFY": 1780, "ICICIBANK": 1150,
    "HINDUNILVR": 2450, "SBIN": 780, "BAJFINANCE": 7100, "BHARTIARTL": 1380, "KOTAKBANK": 1900,
    "LT": 3600, "AXISBANK": 1200, "ASIANPAINT": 2900, "MARUTI": 12500, "SUNPHARMA": 1650,
    "TITAN": 3500, "ULTRACEMCO": 10800, "NESTLEIND": 2450, "WIPRO": 550, "HCLTECH": 1780,
    "POWERGRID": 320, "NTPC": 380, "ONGC": 290, "TECHM": 1680, "DIVISLAB": 4100,
    # Mid Cap
    "PERSISTENT": 5200, "MPHASIS": 2800, "COFORGE": 7500, "LTTS": 5800, "KPITTECH": 1900,
    "TRENT": 6200, "VOLTAS": 1650, "CROMPTON": 380, "POLYCAB": 6800, "HAVELLS": 1750,
    "ALKEM": 5100, "TORNTPHARM": 3300, "JUBLFOOD": 680, "DMART": 4900, "INDIAMART": 3200,
    "PAGEIND": 44000, "SYNGENE": 820, "ASTRAZEN": 7200, "METROPOLIS": 2100, "LALPATHLAB": 2400,
    # Small Cap
    "TANLA": 1050, "MASTEK": 2800, "ROUTE": 1850, "LATENTVIEW": 520, "XCHANGING": 190,
    "REDINGTON": 230, "CAMS": 3600, "CDSL": 1900, "BSE": 3200, "MCX": 4100,
    "NUVAMA": 6800, "360ONE": 1100, "IIFLWAM": 850, "ANGELONE": 2600, "MOTILALOFS": 2100,
    "RATEGAIN": 780, "BIKAJI": 680, "SAPPHIRE": 380, "WESTLIFE": 1050, "SPECIALITY": 1600,
}


def _random_walk(base: float, bars: int, volatility: float = 0.008) -> list:
    """Generate OHLCV candle list using a random walk."""
    candles = []
    price = base
    base_volume = random.randint(50_000, 500_000)
    for i in range(bars):
        change = price * volatility * random.gauss(0, 1)
        open_p = price
        close_p = max(price + change, 1.0)
        high_p  = max(open_p, close_p) * (1 + random.uniform(0, volatility))
        low_p   = min(open_p, close_p) * (1 - random.uniform(0, volatility))
        # Occasionally inject a volume spike
        spike = random.choices([1, random.uniform(2.5, 8.0)], weights=[85, 15])[0]
        volume = int(base_volume * random.uniform(0.8, 1.2) * spike)
        candles.append({
            "open":   round(open_p, 2),
            "high":   round(high_p, 2),
            "low":    round(low_p, 2),
            "close":  round(close_p, 2),
            "volume": volume,
        })
        price = close_p
    return candles


def get_mock_history(symbol: str, interval: str = "5m", days: int = 1) -> list:
    """Return mock OHLCV bars with timestamps for a symbol."""
    bars_per_day = {
        "1m": 375, "5m": 75, "15m": 25, "30m": 13,
        "1hr": 7,  "4hr": 2, "1day": 1,
    }
    bars = bars_per_day.get(interval, 75) * days
    base = SEED_PRICES.get(symbol.upper(), random.randint(200, 5000))
    candles = _random_walk(base, bars)

    # Attach timestamps
    now = datetime.now().replace(second=0, microsecond=0)
    minutes_map = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1hr": 60, "4hr": 240, "1day": 1440}
    step = timedelta(minutes=minutes_map.get(interval, 5))
    start_time = now - step * bars
    result = []
    for i, c in enumerate(candles):
        c["timestamp"] = (start_time + step * i).strftime("%Y-%m-%dT%H:%M:%S")
        result.append(c)
    return result


def get_mock_ltp(symbol: str) -> dict:
    """Return a mock LTP + volume snapshot."""
    base = SEED_PRICES.get(symbol.upper(), random.randint(200, 5000))
    ltp = round(base * random.uniform(0.97, 1.03), 2)
    prev_close = round(base * random.uniform(0.96, 1.00), 2)
    return {
        "symbol":     symbol.upper(),
        "ltp":        ltp,
        "prev_close": prev_close,
        "change_pct": round((ltp - prev_close) / prev_close * 100, 2),
        "volume":     random.randint(100_000, 5_000_000),
        "demo":       True,
    }


def get_mock_scan(interval: str = "5m", threshold: float = 2.0, symbols: list = None) -> list:
    """Run a mock volume spike scan and return ranked results."""
    from watchlist import get_all_symbols
    if symbols is None:
        symbols = get_all_symbols()

    results = []
    for sym in symbols:
        history = get_mock_history(sym, interval, days=1)
        if len(history) < 2:
            continue
        current_vol = history[-1]["volume"]
        avg_vol = sum(c["volume"] for c in history[:-1]) / max(len(history) - 1, 1)
        ratio = round(current_vol / avg_vol, 2) if avg_vol > 0 else 0
        if ratio >= threshold:
            ltp_data = get_mock_ltp(sym)
            results.append({
                "symbol":      sym,
                "ltp":         ltp_data["ltp"],
                "change_pct":  ltp_data["change_pct"],
                "volume":      current_vol,
                "avg_volume":  int(avg_vol),
                "spike_ratio": ratio,
                "interval":    interval,
                "demo":        True,
            })

    results.sort(key=lambda x: x["spike_ratio"], reverse=True)
    return results

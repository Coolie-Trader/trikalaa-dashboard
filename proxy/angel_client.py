"""
angel_client.py – Angel One SmartAPI wrapper.
Handles login, TOTP generation, token caching, and market data fetching.
"""
import pyotp
import logging
from datetime import datetime, timedelta
from config import (
    ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_PASSWORD, ANGEL_TOTP_SECRET, INTERVAL_MAP
)

logger = logging.getLogger(__name__)

_smart_api = None
_access_token = None
_token_expiry = None


def _get_smart_api():
    """Lazy-import SmartConnect to avoid import errors when in demo mode."""
    try:
        from SmartApi import SmartConnect
        return SmartConnect(api_key=ANGEL_API_KEY)
    except ImportError as e:
        raise RuntimeError("smartapi-python package not installed") from e


def login() -> dict:
    """
    Authenticate with Angel One SmartAPI using Client ID, Password, and TOTP.
    Caches the access token in module-level globals.
    """
    global _smart_api, _access_token, _token_expiry

    try:
        totp = pyotp.TOTP(ANGEL_TOTP_SECRET).now()
        _smart_api = _get_smart_api()
        data = _smart_api.generateSession(ANGEL_CLIENT_ID, ANGEL_PASSWORD, totp)

        if data.get("status"):
            _access_token = data["data"]["jwtToken"]
            _token_expiry = datetime.now() + timedelta(hours=8)
            logger.info("Angel One login successful for client: %s", ANGEL_CLIENT_ID)
            return {"success": True, "message": "Login successful"}
        else:
            msg = data.get("message", "Login failed")
            logger.error("Angel One login failed: %s", msg)
            return {"success": False, "message": msg}

    except Exception as e:
        logger.exception("Angel One login exception")
        return {"success": False, "message": str(e)}


def is_logged_in() -> bool:
    """Return True if we have a valid unexpired token."""
    return _smart_api is not None and _access_token is not None and (
        _token_expiry is None or datetime.now() < _token_expiry
    )


def ensure_logged_in():
    """Auto-login if session has expired."""
    if not is_logged_in():
        result = login()
        if not result["success"]:
            raise RuntimeError(f"Angel One login failed: {result['message']}")


def get_ltp(symbol: str, exchange: str = "NSE") -> dict:
    """
    Fetch Last Traded Price + volume for a single symbol.
    Returns dict with ltp, volume, change_pct.
    """
    ensure_logged_in()
    try:
        # SmartAPI requires symbol token; using search to get token
        resp = _smart_api.searchScrip(exchange, symbol)
        if not resp or not resp.get("data"):
            return {"error": f"Symbol {symbol} not found"}
        token = resp["data"][0]["symboltoken"]

        ltp_data = _smart_api.ltpData(exchange, symbol, token)
        if ltp_data.get("status"):
            d = ltp_data["data"]
            ltp = float(d.get("ltp", 0))
            prev_close = float(d.get("close", ltp))
            change_pct = round((ltp - prev_close) / prev_close * 100, 2) if prev_close else 0
            return {
                "symbol":     symbol,
                "ltp":        ltp,
                "prev_close": prev_close,
                "change_pct": change_pct,
                "volume":     int(d.get("tradedQuantity", 0)),
                "demo":       False,
            }
        return {"error": ltp_data.get("message", "LTP fetch failed")}
    except Exception as e:
        logger.exception("get_ltp error for %s", symbol)
        return {"error": str(e)}


def get_candles(symbol: str, interval: str = "5m", days: int = 1, exchange: str = "NSE") -> list:
    """
    Fetch OHLCV candle data for a symbol.
    
    Args:
        symbol:   NSE symbol string
        interval: UI interval key e.g. '5m', '1hr', '1day'
        days:     number of trading days to fetch
        exchange: 'NSE' or 'BSE'

    Returns:
        List of candle dicts with timestamp, open, high, low, close, volume.
    """
    ensure_logged_in()
    angel_interval = INTERVAL_MAP.get(interval, "FIVE_MINUTE")

    try:
        # Resolve symbol token
        resp = _smart_api.searchScrip(exchange, symbol)
        if not resp or not resp.get("data"):
            return []
        token = resp["data"][0]["symboltoken"]

        to_date   = datetime.now()
        from_date = to_date - timedelta(days=days + 1)  # +1 to account for non-trading days

        params = {
            "exchange":    exchange,
            "symboltoken": token,
            "interval":    angel_interval,
            "fromdate":    from_date.strftime("%Y-%m-%d %H:%M"),
            "todate":      to_date.strftime("%Y-%m-%d %H:%M"),
        }
        candle_resp = _smart_api.getCandleData(params)
        if not candle_resp or not candle_resp.get("status"):
            logger.warning("Candle fetch failed for %s: %s", symbol, candle_resp)
            return []

        result = []
        for bar in candle_resp["data"]:
            # bar format: [timestamp, open, high, low, close, volume]
            result.append({
                "timestamp": bar[0],
                "open":      bar[1],
                "high":      bar[2],
                "low":       bar[3],
                "close":     bar[4],
                "volume":    bar[5],
            })
        return result

    except Exception as e:
        logger.exception("get_candles error for %s", symbol)
        return []

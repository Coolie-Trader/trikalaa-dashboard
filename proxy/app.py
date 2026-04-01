import os
import logging
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from config import DEMO_MODE, DEFAULT_THRESHOLD, DEFAULT_INTERVAL

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)

_DASHBOARD_DIR = os.path.join(os.path.dirname(__file__), "..", "dashboard")

app = Flask(__name__, static_folder=_DASHBOARD_DIR, static_url_path="/static")
CORS(app)  # Allow browser (dashboard) to call this proxy

# ── Serve dashboard ────────────────────────────────────────────────────────────

@app.route("/")
@app.route("/dashboard")
def serve_dashboard():
    return send_from_directory(_DASHBOARD_DIR, "dashboard.html")


def _angel():
    import angel_client
    return angel_client

def _scanner():
    import scanner
    return scanner

def _mock():
    import mock_data
    return mock_data

def _watchlist():
    import watchlist
    return watchlist


# ── Health / Status ────────────────────────────────────────────────────────────

@app.route("/api/status", methods=["GET"])
def status():
    logged_in = False
    if not DEMO_MODE:
        try:
            logged_in = _angel().is_logged_in()
        except Exception:
            pass
    return jsonify({
        "status":    "ok",
        "demo_mode": DEMO_MODE,
        "logged_in": logged_in,
        "version":   "1.0.0",
    })


# ── Login ──────────────────────────────────────────────────────────────────────

@app.route("/api/login", methods=["POST"])
def login():
    if DEMO_MODE:
        return jsonify({"success": False, "message": "Running in demo mode – no credentials configured"}), 200
    result = _angel().login()
    return jsonify(result), 200 if result["success"] else 401


# ── Volume Spike Scan ──────────────────────────────────────────────────────────

@app.route("/api/scan", methods=["GET"])
def scan():
    interval  = request.args.get("interval",  DEFAULT_INTERVAL)
    threshold = float(request.args.get("threshold", DEFAULT_THRESHOLD))
    symbols   = request.args.get("symbols", None)
    if symbols:
        symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    else:
        symbol_list = _watchlist().get_all_symbols()

    if DEMO_MODE:
        results = _mock().get_mock_scan(interval, threshold, symbol_list)
    else:
        def _fetch_candles(sym, iv):
            return _angel().get_candles(sym, iv, days=1)
        results = _scanner().run_scan(
            symbol_list, interval=interval, threshold=threshold,
            get_candles_fn=_fetch_candles
        )

    return jsonify({
        "demo":      DEMO_MODE,
        "interval":  interval,
        "threshold": threshold,
        "count":     len(results),
        "results":   results,
    })


# ── Single Quote ───────────────────────────────────────────────────────────────

@app.route("/api/quote", methods=["GET"])
def quote():
    symbol = request.args.get("symbol", "").strip().upper()
    if not symbol:
        return jsonify({"error": "symbol parameter required"}), 400

    if DEMO_MODE:
        data = _mock().get_mock_ltp(symbol)
    else:
        data = _angel().get_ltp(symbol)

    if "error" in data:
        return jsonify(data), 404
    return jsonify(data)


# ── Historical Candles ─────────────────────────────────────────────────────────

@app.route("/api/history", methods=["GET"])
def history():
    symbol   = request.args.get("symbol", "").strip().upper()
    interval = request.args.get("interval", DEFAULT_INTERVAL)
    days     = int(request.args.get("days", 1))

    if not symbol:
        return jsonify({"error": "symbol parameter required"}), 400

    if DEMO_MODE:
        candles = _mock().get_mock_history(symbol, interval, days)
    else:
        candles = _angel().get_candles(symbol, interval, days)

    return jsonify({
        "symbol":   symbol,
        "interval": interval,
        "days":     days,
        "demo":     DEMO_MODE,
        "candles":  candles,
    })


# ── Watchlist Management ───────────────────────────────────────────────────────

@app.route("/api/watchlist", methods=["GET"])
def get_watchlist():
    return jsonify(_watchlist().get_watchlist())


@app.route("/api/watchlist", methods=["POST"])
def add_to_watchlist():
    data   = request.get_json(force=True) or {}
    symbol = data.get("symbol", "").strip().upper()
    if not symbol:
        return jsonify({"error": "symbol field required"}), 400
    return jsonify(_watchlist().add_symbol(symbol))


@app.route("/api/watchlist/<symbol>", methods=["DELETE"])
def remove_from_watchlist(symbol):
    return jsonify(_watchlist().remove_symbol(symbol.upper()))


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mode_str = "DEMO" if DEMO_MODE else "LIVE"
    logger.info("=" * 60)
    logger.info("  Trikalaa_Scanner Proxy  –  mode: %s", mode_str)
    logger.info("  Listening on http://localhost:5000")
    logger.info("=" * 60)

    if not DEMO_MODE:
        # Auto-login on startup
        try:
            result = _angel().login()
            if result["success"]:
                logger.info("Angel One auto-login: SUCCESS")
            else:
                logger.warning("Angel One auto-login FAILED: %s", result["message"])
        except Exception as e:
            logger.error("Angel One auto-login exception: %s", e)

    app.run(host="0.0.0.0", port=5000, debug=False)

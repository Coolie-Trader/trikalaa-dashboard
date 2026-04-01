# Trikalaa Scanner

> A real-time **NSE Volume Spike Scanner** web dashboard powered by Angel One SmartAPI, with a local Python Flask proxy and a premium dark-mode browser UI.

---

## Features

- 🔍 **Volume spike detection** with configurable threshold (1.5× – 10×)
- ⏱ **Multi-timeframe**: 1m, 5m, 15m, 30m, 1hr, 4hr, 1Day
- 📋 **Watchlist**: Large / Mid / Small Cap presets + add/remove custom symbols
- 📊 **Interactive volume chart** with LTP line overlay (Chart.js)
- 🎭 **Demo mode**: fully functional out-of-the-box without credentials
- 🟢 **Live mode**: Angel One SmartAPI integration via TOTP auth

---

## Project Structure

```
Trikalaa_Scanner.Siva/
├── proxy/
│   ├── app.py           ← Flask proxy (run this first)
│   ├── angel_client.py  ← Angel One SmartAPI wrapper
│   ├── scanner.py       ← Volume spike logic
│   ├── watchlist.py     ← Symbol lists + add/remove
│   ├── mock_data.py     ← Demo/mock OHLCV data
│   ├── config.py        ← Env var loader
│   └── requirements.txt
├── dashboard/
│   ├── index.html
│   ├── css/style.css
│   └── js/
│       ├── api.js       ← Proxy API calls
│       ├── scanner.js   ← Table + polling
│       ├── charts.js    ← Chart.js volume chart
│       ├── watchlist.js ← Watchlist panel
│       └── app.js       ← Bootstrap
├── .env.example
├── .gitignore
└── README.md
```

---

## Quick Start

### Step 1 — Install Python dependencies

```powershell
cd proxy
pip install -r requirements.txt
```

### Step 2 — Configure credentials (optional for live data)

```powershell
Copy-Item .env.example .env
notepad .env      # fill in your Angel One credentials
```

> **Skip this step** to run in **Demo mode** with realistic mock data.

### Step 3 — Start the proxy

```powershell
python proxy/app.py
```

You should see:
```
Trikalaa_Scanner Proxy  –  mode: DEMO   (or LIVE)
Listening on http://localhost:5000
```

### Step 4 — Open the dashboard

Open `dashboard/index.html` in your browser, **or** serve it:

```powershell
python -m http.server 8080 --directory dashboard
# Then open: http://localhost:8080
```

---

## API Endpoints (Flask proxy on port 5000)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/status` | Health check + demo/live mode |
| POST | `/api/login` | Trigger Angel One login |
| GET | `/api/scan?interval=5m&threshold=2` | Run volume spike scan |
| GET | `/api/quote?symbol=RELIANCE` | Single symbol LTP |
| GET | `/api/history?symbol=TCS&interval=5m&days=1` | OHLCV candles |
| GET | `/api/watchlist` | Get all watchlist categories |
| POST | `/api/watchlist` | Add symbol `{ "symbol": "XYZ" }` |
| DELETE | `/api/watchlist/XYZ` | Remove custom symbol |

---

## Angel One Credentials

| Variable | Description |
|----------|-------------|
| `ANGEL_API_KEY` | Create at [smartapi.angelbroking.com](https://smartapi.angelbroking.com/) |
| `ANGEL_CLIENT_ID` | Your broker client ID (e.g. `A123456`) |
| `ANGEL_PASSWORD` | Angel One login password |
| `ANGEL_TOTP_SECRET` | Base32 TOTP secret from your 2FA authenticator |

---

## Spike Thresholds

| Colour | Spike Ratio | Meaning |
|--------|-------------|---------|
| Blue (normal) | 2× – 2.9× | Moderate spike |
| Amber | 3× – 4.9× | Strong spike |
| Red | 5×+ | Extreme spike |

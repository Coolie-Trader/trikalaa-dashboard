import os
from dotenv import load_dotenv

load_dotenv()

ANGEL_API_KEY     = os.getenv("ANGEL_API_KEY", "")
ANGEL_CLIENT_ID   = os.getenv("ANGEL_CLIENT_ID", "")
ANGEL_PASSWORD    = os.getenv("ANGEL_PASSWORD", "")
ANGEL_TOTP_SECRET = os.getenv("ANGEL_TOTP_SECRET", "")

# Auto-enable demo mode when credentials are missing
DEMO_MODE = not all([ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_PASSWORD, ANGEL_TOTP_SECRET])

# Volume scanner defaults
DEFAULT_THRESHOLD  = 2.0   # spike ratio multiplier
DEFAULT_LOOKBACK   = 20    # number of bars to compute average volume
DEFAULT_INTERVAL   = "5m"

# Interval map: UI label → Angel One SmartAPI interval string
INTERVAL_MAP = {
    "1m":   "ONE_MINUTE",
    "5m":   "FIVE_MINUTE",
    "15m":  "FIFTEEN_MINUTE",
    "30m":  "THIRTY_MINUTE",
    "1hr":  "ONE_HOUR",
    "4hr":  "FOUR_HOUR",
    "1day": "ONE_DAY",
}

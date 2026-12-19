"""Ticker universe. Constituents change: edit scanner/universe.json to override."""
from __future__ import annotations

import json
from pathlib import Path

NIFTY_50 = [
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK", "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV",
    "BEL", "BHARTIARTL", "CIPLA", "COALINDIA", "DRREDDY", "EICHERMOT", "ETERNAL", "GRASIM", "HCLTECH", "HDFCBANK",
    "HDFCLIFE", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDIGO", "INFY", "ITC", "JIOFIN", "JSWSTEEL", "KOTAKBANK",
    "LT", "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC", "POWERGRID", "RELIANCE", "SBILIFE", "SBIN", "SHRIRAMFIN",
    "SUNPHARMA", "TATACONSUM", "TATASTEEL", "TCS", "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO", "MAXHEALTH", "TMPV",
]
NEXT_50 = [
    "ABB", "ADANIGREEN", "ADANIPOWER", "AMBUJACEM", "BAJAJHLDNG", "BANKBARODA", "BOSCHLTD", "BPCL", "BRITANNIA",
    "CANBK", "CGPOWER", "CHOLAFIN", "DABUR", "DLF", "DMART", "GAIL", "GODREJCP", "HAVELLS", "HAL", "HYUNDAI",
    "ICICIGI", "IOC", "IRFC", "JINDALSTEL", "LICI", "LODHA", "NAUKRI", "PFC", "PIDILITIND", "PNB", "RECLTD",
    "SHREECEM", "SIEMENS", "SOLARINDS", "TORNTPHARM", "TVSMOTOR", "UNITDSPR", "VBL", "VEDL", "ZYDUSLIFE",
]


def load_universe(include_next50: bool, path: str | Path | None = None) -> list[str]:
    if path and Path(path).exists():
        return json.loads(Path(path).read_text())
    return NIFTY_50 + (NEXT_50 if include_next50 else [])

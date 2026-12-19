"""Best-effort NSE holiday calendar.

The authoritative check is data-driven: scan.py skips when ^NSEI has no new session.
nse_holidays.json is a convenience pre-filter — verify it against NSE's yearly circular.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

_FILE = Path(__file__).resolve().parent.parent / "nse_holidays.json"


def load_holidays() -> set[str]:
    return set(json.loads(_FILE.read_text())["dates"]) if _FILE.exists() else set()


def is_trading_day(d: date, holidays: set[str] | None = None) -> bool:
    holidays = load_holidays() if holidays is None else holidays
    return d.weekday() < 5 and d.isoformat() not in holidays
